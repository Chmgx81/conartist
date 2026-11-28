"""The model, reached only through the Sprites connector gateway.

Design rules, because this file talks to a remote model:

1. The Sprite holds no API key. Every call goes to
   ``https://api.sprites.dev/v1/gateway/<provider>/<connection>/...``
   and the gateway attaches the credential. Nothing secret is on disk here.
2. The connector is discovered from ``/v1/gateway/list`` and cached, so no
   connection id is hardcoded and a rotated connector keeps working.
3. Every failure returns None. Grading never depends on the model, so a broken
   connector costs explanation quality and nothing else.

Run ``python3 -m conartist.model`` inside the Sprite to see what it found.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from typing import NamedTuple

GATEWAY_LIST_URL = "https://api.sprites.dev/v1/gateway/list"

# Connector identifiers to look for, best first. A custom-API connector is
# matched by its name, which is why the same string can appear as either.
PROVIDERS: tuple[str, ...] = ("openrouter", "ollama")

PRIMARY_MODEL = "openai/gpt-4o-mini"
FALLBACK_SUFFIX = ":free"

# The gateway forwards the path to the provider more or less unchanged, so the
# path a caller appends depends on how the connector was made. A connector that
# Sprites ships for the provider keeps the version segment on the gateway path:
# its usage snippet is <gateway base>/v1/chat/completions. A custom API
# connector stores the base URL as the caller typed it, so the caller already
# put /api/v1 in it and the route is the plain /chat/completions.
PROVIDER_ROUTES: tuple[str, str] = ("/v1/chat/completions", "/v1/models")
CUSTOM_ROUTES: tuple[str, str] = ("/chat/completions", "/models")

# The list endpoint is a network call, so its answer is cached. A health check
# reports the cached value and never pays for a lookup itself.
DISCOVERY_TTL_SECONDS = 300.0
REQUEST_TIMEOUT = 45.0

class Endpoint(NamedTuple):
    """One usable connector: what to call it and where its routes are."""

    label: str
    base: str
    chat: str
    models: str


_discovered: Endpoint | None = None
_discovered_at: float | None = None
# The last connector this process actually found. Kept apart from the cache
# above because a refresh can fail for a moment and the cache then reads as
# "no connector", which is a different claim from "the lookup failed". The
# page turns an empty name into "Code only" and the drill line into silence,
# so a single flaky lookup was hiding the agent on a machine that was working.
_found: Endpoint | None = None
_fallback_model: str | None = None

SYSTEM_PROMPT = (
    "You write short messages for a scam-awareness trainer. Be calm and "
    "specific. Never invent details that are not in the text you are given. "
    "Never use emoji or markdown."
)


def _https(url: str) -> str:
    """Refuse anything that is not https, so a bad value cannot widen this."""
    return url if url.startswith("https://") else ""


def _get_json(url: str, timeout: float = 10.0) -> dict[str, object] | None:
    request = urllib.request.Request(url, method="GET")  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            payload = json.loads(response.read().decode())
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    return payload if isinstance(payload, dict) else None


def connections() -> list[dict[str, object]]:
    """Every connector this org has granted to this Sprite."""
    payload = _get_json(GATEWAY_LIST_URL)
    if not payload:
        return []
    found = payload.get("connections")
    return found if isinstance(found, list) else []


def describe(connection: dict[str, object]) -> tuple[str, str]:
    """The label a human recognises and the gateway base URL."""
    label = str(connection.get("name") or connection.get("provider") or "model")
    base = _https(str(connection.get("gateway_base_url", ""))).rstrip("/")
    return label, base


def routes(connection: dict[str, object]) -> tuple[str, str]:
    """Chat and model-list paths for this kind of connector."""
    provider = str(connection.get("provider", "")).lower()
    return CUSTOM_ROUTES if provider == "custom_api" else PROVIDER_ROUTES


def connection(refresh: bool = False) -> Endpoint | None:
    """First usable connector, cached for a few minutes."""
    global _discovered, _discovered_at, _found

    # None, not 0.0: a machine that booted seconds ago has a monotonic clock
    # near zero, and 0.0 would read as "looked up a moment ago".
    if (
        not refresh
        and _discovered_at is not None
        and time.monotonic() - _discovered_at < DISCOVERY_TTL_SECONDS
    ):
        return _discovered

    _discovered = None
    available = connections()
    for wanted in PROVIDERS:
        for candidate in available:
            label, base = describe(candidate)
            names = {
                str(candidate.get("provider", "")).lower(),
                str(candidate.get("name", "")).lower(),
                label.lower(),
            }
            if wanted in names and base:
                chat, models = routes(candidate)
                _discovered = Endpoint(label, base, chat, models)
                break
        if _discovered:
            break

    if _discovered is not None:
        _found = _discovered

    _discovered_at = time.monotonic()
    return _discovered


def warm(attempts: int = 3, pause: float = 2.0) -> None:
    """Look the connector up before anyone asks, retrying a boot-time miss.

    A Sprite that has just started can answer the discovery call before its
    network is up. Without a retry the cache stays empty until the first
    visitor's answer, which is exactly when the page makes its claims.
    """
    for attempt in range(attempts):
        if connection(refresh=True) is not None:
            return
        if attempt + 1 < attempts:
            time.sleep(pause)


def available() -> bool:
    return connection() is not None


def model_name() -> str:
    found = connection()
    return PRIMARY_MODEL if found else ""


def cached_name() -> str:
    """Model id from the last lookup. Never touches the network.

    The answer is the last thing actually found, however old it is. Expiring an
    idle cache to "" made the badge read "Code only" on a machine whose
    connector was working perfectly, which is a false negative in the one place
    the page makes a claim about itself. A connector that is revoked corrects
    this on the next real call.
    """
    return PRIMARY_MODEL if (_discovered or _found) else ""


def forget_connection() -> None:
    """Force the next call to look the connector up again.

    Also drops what was last found, so a revoked connector stops being
    reported as ready. Only an explicit forget does that; a refresh that fails
    on its own leaves the last find in place.
    """
    global _discovered, _discovered_at, _fallback_model, _found
    _discovered = None
    _discovered_at = None
    _fallback_model = None
    _found = None


def _free_model(endpoint: Endpoint) -> str | None:
    """First free model the provider advertises. None if the list fails."""
    global _fallback_model
    if _fallback_model:
        return _fallback_model

    payload = _get_json(endpoint.base + endpoint.models)
    if not payload:
        return None
    entries = payload.get("data")
    if not isinstance(entries, list):
        return None
    for entry in entries:
        model_id = str(entry.get("id", "")) if isinstance(entry, dict) else ""
        if model_id.endswith(FALLBACK_SUFFIX):
            _fallback_model = model_id
            return model_id
    return None


def _chat(
    endpoint: Endpoint, model_id: str, prompt: str, max_tokens: int, timeout: float
) -> str | None:
    body = json.dumps(
        {
            "model": model_id,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4,
            "max_tokens": max_tokens,
            "stream": False,
        }
    ).encode()
    request = urllib.request.Request(  # noqa: S310 - https enforced in _https
        endpoint.base + endpoint.chat,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            payload = json.loads(response.read().decode())
        message = payload["choices"][0]["message"]["content"]
    except (
        urllib.error.URLError,
        TimeoutError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OSError,
    ):
        return None

    cleaned = " ".join(str(message).split())
    return cleaned or None


def complete(
    prompt: str,
    *,
    max_tokens: int = 160,
    timeout: float = REQUEST_TIMEOUT,
    fallback: bool = True,
) -> str | None:
    """One chat completion, or None. Never raises.

    ``fallback`` retries once on a free model when the paid one fails, which
    covers an unfunded account. A caller on a request path turns it off: a
    second attempt is a second wait, and the drill that has just been written
    is worth more than the retry.
    """
    endpoint = connection()
    if not endpoint:
        return None

    written = _chat(endpoint, PRIMARY_MODEL, prompt, max_tokens, timeout)
    if written is not None:
        return written

    if fallback:
        spare = _free_model(endpoint)
        if spare:
            written = _chat(endpoint, spare, prompt, max_tokens, timeout)
            if written is not None:
                return written

    # A failed completion is not a missing connector. The model can time out,
    # rate-limit, or write text the validators reject, and none of that says
    # the gateway is gone. Forgetting the endpoint here flipped the header to
    # "Code only" and stopped the next targeted drill from being written,
    # because every rejected sample wiped the discovery cache.
    return None


def main() -> None:
    """Print what this Sprite can reach. Handy inside the Sprite."""
    listed = connections()
    if not listed:
        print("no connectors granted to this Sprite")
    for candidate in listed:
        label, base = describe(candidate)
        print(f"{label}: {base or '(no gateway url)'}")
    print("chosen:", model_name() or "none")


if __name__ == "__main__":
    main()
    sys.exit(0)
