"""The model, reached only through the Sprites connector gateway.

Design rules, because this file talks to a remote model:

1. The Sprite holds no API key. Every call goes to
   ``https://api.sprites.dev/v1/gateway/<provider>/<connection>/...``
   and the gateway attaches the credential. Nothing secret is ever on disk here.
2. The connector is discovered from ``/v1/gateway/list`` at call time, so the
   code does not hardcode a connection id that rotates.
3. Every failure returns None. The product grades with code, so a missing
   model costs explanation quality and nothing else.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

GATEWAY_LIST_URL = "https://api.sprites.dev/v1/gateway/list"

# Preference order. OpenRouter is the managed connector, so it needs no
# account of the user's own; Ollama is the bring-your-own-key alternative.
PROVIDERS: tuple[str, ...] = ("openrouter", "ollama")

# Model ids are provider-specific and are not interchangeable.
DEFAULT_MODELS: dict[str, str] = {
    "openrouter": "openai/gpt-4o-mini",
    "ollama": "gpt-oss:20b",
}

REQUEST_TIMEOUT = 45.0

# The list endpoint is a network call, so its answer is cached. A health check
# reports the cached value and never pays for a lookup itself.
DISCOVERY_TTL_SECONDS = 300.0
_discovered_at = 0.0
_discovered: tuple[str, str] | None = None

SYSTEM_PROMPT = (
    "You write one short sentence at a time for a scam-awareness trainer. "
    "Be calm and specific. Never invent details that are not in the text you "
    "are given. Never use emoji or markdown."
)


def _https(url: str) -> str:
    """Refuse anything that is not https, so a bad env value cannot widen this."""
    return url if url.startswith("https://") else ""


def gateway_base(provider: str) -> str:
    """Look up a connected provider's gateway base URL, or "" if not connected."""
    request = urllib.request.Request(GATEWAY_LIST_URL, method="GET")  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
            payload = json.loads(response.read().decode())
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return ""

    for connection in payload.get("connections", []):
        if connection.get("provider") != provider:
            continue
        base = _https(str(connection.get("gateway_base_url", "")))
        if base:
            return base.rstrip("/")
    return ""


def connection(refresh: bool = False) -> tuple[str, str] | None:
    """First connected provider and its base URL, in preference order.

    Cached for a few minutes, because every drill answer and every scheduled
    pass would otherwise pay for a second round trip.
    """
    global _discovered, _discovered_at

    if not refresh and time.monotonic() - _discovered_at < DISCOVERY_TTL_SECONDS:
        return _discovered

    _discovered = None
    for provider in PROVIDERS:
        base = gateway_base(provider)
        if base:
            _discovered = (provider, base)
            break
    _discovered_at = time.monotonic()
    return _discovered


def available() -> bool:
    return connection() is not None


def model_name() -> str:
    """Model id in use, or "" when no connector is connected."""
    found = connection()
    return DEFAULT_MODELS[found[0]] if found else ""


def cached_name() -> str:
    """Model id from the cached lookup only. Never touches the network."""
    if time.monotonic() - _discovered_at >= DISCOVERY_TTL_SECONDS:
        return ""
    return DEFAULT_MODELS[_discovered[0]] if _discovered else ""


def forget_connection() -> None:
    """Force the next call to look the connector up again."""
    global _discovered, _discovered_at
    _discovered = None
    _discovered_at = 0.0


def complete(prompt: str, *, max_tokens: int = 160) -> str | None:
    """One chat completion, or None. Never raises."""
    found = connection()
    if not found:
        return None
    provider, base = found

    body = json.dumps(
        {
            "model": DEFAULT_MODELS[provider],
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
        f"{base}/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:  # noqa: S310
            payload = json.loads(response.read().decode())
        text = payload["choices"][0]["message"]["content"]
    except (
        urllib.error.URLError,
        TimeoutError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OSError,
    ):
        # A broken connector must never take the trainer down. Forget the
        # lookup so the next call rediscovers instead of trusting a stale one.
        forget_connection()
        return None

    cleaned = " ".join(str(text).split())
    return cleaned or None
