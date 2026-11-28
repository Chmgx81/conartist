"""New drill bodies written by the model, accepted or rejected by code.

Why generate at all: a family trains for weeks, and a fixed corpus of messages
runs out. The model writes fresh wording for a template the author already
wrote, so the daily drill does not start to look familiar.

Why the code still decides: the model can only re-word. The template carries
the category, the difficulty and the list of red flags, so the answer key is
fixed before the model speaks. Every generated body then has to pass the checks
below, and a body that fails is thrown away with no user-visible trace.

The safety property that makes this defensible: every URL a generated drill
may contain ends in ``.invalid``, a top-level domain reserved by RFC 2606 that
can never resolve. Even if someone screenshotted a drill and sent it to a
relative, the link would go nowhere. No real phone number or account number can
survive the digit check either.
"""

from __future__ import annotations

import hashlib
import re
from urllib.parse import urlsplit

from . import model
from .corpus import DOMAIN_RE, FLAG_CUES, Drill, cue_pattern

MIN_LENGTH = 40
MAX_LENGTH = 320

URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
DIGIT_RUN_RE = re.compile(r"\d[\d\s-]{8,}")
SYNTHETIC_TLD = ".invalid"

# A European message may carry one of these. They are not ASCII, but they are
# ordinary text, so the ASCII rule exists to keep emoji and control characters
# out, not to ban a currency.
CURRENCY_SYMBOLS = ("€", "£")


def _plain_text(body: str) -> bool:
    """ASCII, plus the currency symbols a real message may use."""
    for symbol in CURRENCY_SYMBOLS:
        body = body.replace(symbol, "")
    return body.isascii()


PROMPT = """You are writing ONE fake scam message for a training drill. It is
never sent to anyone. A family member reads it in a web app, picks a safe
action, and is scored.

Write a NEW message with the same shape as this one. Do not copy its sentences:

SENDER: {sender}
MESSAGE: {body}

Write it the way it would really arrive on a phone:
- One line, {min_len} to {max_len} characters, plain ASCII, no emoji, no markdown.
- Ordinary, slightly hurried phrasing. Short sentences. At most one exclamation mark.
- Keep the template's currency and country. Do not introduce a new one.
- Either a concrete detail (a reference number, a time, an amount) or a plain request.
- Do not open with "Dear customer" or "Dear beneficiary".
- Keep these warning signs present: {flags}.
- If you include a link, its host must end in {tld}, for example
  https://brand-name.pay-{tld}/track . Never use a real domain.
- If you include a phone number, the digits must contain 000. No real account numbers.
- Never mention that this is a drill or a test.
- Reply with the message text only, nothing else."""


def _has_cue(body: str, flag: str) -> bool:
    cues = FLAG_CUES.get(flag)
    if not cues:
        return True
    return any(cue_pattern(cue).search(body) for cue in cues)


def hosts(body: str) -> list[str]:
    """Every host the text names, parsed the way a browser would parse it.

    A substring check is not enough: ``https://evil.com?.invalid/pay`` and
    ``https://x.invalid@evil.com`` both end in ``.invalid`` as text and both
    open evil.com in a browser. So a URL is parsed, and anything left after the
    URLs are removed that still looks like a domain is a bare host, which
    counts too.
    """
    found: list[str] = []
    remainder = body
    for url in URL_RE.findall(body):
        remainder = remainder.replace(url, " ", 1)
        try:
            found.append(urlsplit(url).hostname or "")
        except ValueError:
            found.append("")
    found.extend(DOMAIN_RE.findall(remainder))
    return found


def check(body: str, template: Drill) -> str | None:
    """Return None if the body is acceptable, else the reason it is not."""
    if not MIN_LENGTH <= len(body) <= MAX_LENGTH:
        return "length"
    if "\n" in body or "\r" in body:
        return "not one line"
    if not _plain_text(body):
        return "not ascii"
    if any(mark in body for mark in ("*", "_", "#", "|")):
        return "markdown"

    named = hosts(body)
    for host in named:
        if not host or not host.lower().endswith(SYNTHETIC_TLD):
            return "real domain"
    wants_link = "lookalike_domain" in template.flags
    if wants_link and not named:
        return "missing link"
    if not wants_link and named:
        return "unexpected link"

    # Cues are read from the prose only: a word that appears in a URL path says
    # nothing about what the message is asking the reader to do.
    prose = URL_RE.sub(" ", body)

    for run in DIGIT_RUN_RE.findall(body):
        digits = re.sub(r"\D", "", run)
        if len(digits) >= 9 and "000" not in digits:
            return "real-looking number"

    for flag in template.flags:
        if not _has_cue(prose, flag):
            return f"missing cue for {flag}"

    if body.strip().lower() == template.body.strip().lower():
        return "identical to template"

    return None


def build_prompt(template: Drill) -> str:
    return PROMPT.format(
        sender=template.sender,
        body=template.body,
        min_len=MIN_LENGTH,
        max_len=MAX_LENGTH,
        flags=", ".join(template.flags),
        tld=SYNTHETIC_TLD,
    )


def key_for(body: str) -> str:
    """Stable key from the body, so the same text is never stored twice."""
    digest = hashlib.sha1(body.encode(), usedforsecurity=False).hexdigest()
    return f"gen-{digest[:12]}"


def from_template(template: Drill, *, reason: str = "") -> Drill | None:
    """Ask the model for one variation. None if it is unavailable or rejected.

    ``reason`` marks the result as written for one person. It is carried into
    the drill so the screen can explain why the message exists, and it is the
    only difference between a scheduled drill and a targeted one.
    """
    body = model.complete(build_prompt(template), max_tokens=200)
    if body is None:
        return None

    body = body.strip().strip('"').strip()
    if check(body, template) is not None:
        return None

    return Drill(
        key=key_for(body),
        category=template.category,
        level=template.level,
        sender=template.sender,
        body=body,
        flags=template.flags,
        safe_actions=template.safe_actions,
        is_scam=template.is_scam,
        origin="generated",
        channel=template.channel,
        handle=template.handle,
        reason=reason,
    )
