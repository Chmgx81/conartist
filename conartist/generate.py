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
from .corpus import CATEGORY_LABELS, DOMAIN_RE, FLAG_CUES, FLAGS, Drill, cue_pattern

MIN_LENGTH = 40
MAX_LENGTH = 320

URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
# The prompt names the parts of the drill, and a model that copies those names
# has written notes about a message instead of a message.
LABEL_RE = re.compile(r"\b(SENDER|MESSAGE|SUBJECT|DRILL)\s*:", re.IGNORECASE)
# A phone number is written differently in every country and every habit:
# 0800 123 4567, (555) 123-4567, 555.123.4567. Separators are removed before
# the digits are counted, so the punctuation a writer picks cannot hide one.
SEPARATORS_RE = re.compile(r"[\s\-()./,]")
PHONE_DIGITS_RE = re.compile(r"\d{9,}")
SYNTHETIC_TLD = ".invalid"

# A European message may carry one of these. They are not ASCII, but they are
# ordinary text, so the ASCII rule exists to keep emoji and control characters
# out, not to ban a currency.
CURRENCY_SYMBOLS = ("€", "£")

# Curly quotes and dashes are not a safety problem, they are what a phone
# keyboard produces. Folding them keeps the check honest about what it is
# rejecting: real links and real numbers, not typography.
TYPOGRAPHIC = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u00a0": " ",
    }
)


def _tidy(body: str) -> str:
    """One line of ASCII prose, the way a message would arrive."""
    return " ".join(body.translate(TYPOGRAPHIC).split())


def _plain_text(body: str) -> bool:
    """ASCII, plus the currency symbols a real message may use."""
    for symbol in CURRENCY_SYMBOLS:
        body = body.replace(symbol, "")
    return body.isascii()


PROMPT = """You write ONE fake scam message for a training drill. It is never
sent to anyone. A family member reads it on a phone in a web app, picks a safe
action, and is scored.

Here is the drill it replaces, for length and shape only. Do not reuse its
sentences, and do not repeat any of these instructions:

"{body}"

It arrived as a text from {sender}.

Write the replacement. Rules:
- The message text only. No labels, no headings, no quotation marks, no notes.
- One line, {min_len} to {max_len} characters, plain ASCII, no emoji, no markdown.
- It must read like a real message on a phone: plain, a little hurried, at most
  one exclamation mark, and it must not open with "Dear customer".
- Keep the same country and currency as the original.
- It must still be the same kind of approach as the original: {category}.
- Name one concrete thing: a reference number, a time, an amount, or a deadline.
- It must carry every warning sign below, in its own words:
{flags}
{link_rule}
- If it names a phone number, its digits must contain 000. No account numbers.
- Never say that it is a drill, a test, or an example."""


def _flag_lines(template: Drill) -> str:
    """The warning signs, in the words a person would use for them.

    The answer key calls them things like ``authority_claim``, which says
    nothing to a model writing a message. Each line carries the plain-English
    description and a few words that make the sign visible in the text, so the
    body the model returns can pass the same cue check the corpus was held to.
    """
    lines = []
    for flag in template.flags:
        text = FLAGS.get(flag, flag)
        cues = ", ".join(FLAG_CUES.get(flag, ())[:4])
        line = f"  - {text} Words that carry it: {cues}." if cues else f"  - {text}"
        lines.append(line)
    return "\n".join(lines)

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
    if any(mark in body for mark in ("*", "_", "|")):
        return "markdown"
    # A heading is a line that starts with "#". A reference number such as
    # "ref #12345" is ordinary text and must not be rejected as markdown.
    if body.startswith("#"):
        return "markdown"
    if LABEL_RE.search(body):
        return "prompt labels left in"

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

    for run in PHONE_DIGITS_RE.findall(SEPARATORS_RE.sub("", body)):
        if "000" not in run:
            return "real-looking number"

    for flag in template.flags:
        if not _has_cue(prose, flag):
            return f"missing cue for {flag}"

    if body.strip().lower() == template.body.strip().lower():
        return "identical to template"

    return None


WITH_LINK = """- It must contain one web address whose host ends in .invalid, the
  domain reserved for examples, like https://brand-name.pay.invalid/track .
  Never a real domain."""
WITHOUT_LINK = """- It must not contain a web address of any kind. The original had
  none, and a link changes what the drill is testing."""


def build_prompt(template: Drill) -> str:
    wants_link = "lookalike_domain" in template.flags
    return PROMPT.format(
        sender=template.sender,
        body=template.body,
        min_len=MIN_LENGTH,
        max_len=MAX_LENGTH,
        flags=_flag_lines(template),
        link_rule=WITH_LINK if wants_link else WITHOUT_LINK,
        category=CATEGORY_LABELS.get(template.category, template.category),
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

    body = _tidy(body).strip('"').strip()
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
