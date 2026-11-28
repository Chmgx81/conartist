"""The sentence that carries a warning sign.

A red flag is a claim about a message: "this asks for a payment", "this is
urgent". A claim on its own reads as a lecture. This module finds the text that
makes the claim true, so the panel can say *this* is the line, rather than
describe the category of danger in the abstract.

Two rules keep it honest:

1. A quote is only produced when the message really contains a cue for the flag
   (``corpus.FLAG_CUES``), matched with the same rule the generated-drill
   validator uses. No cue, no quote, and the panel shows the explanation alone.
   It never invents evidence.
2. Some flags are not about a sentence at all. A lookalike address is the host
   itself; a mismatched or official-sounding sender is the identifier the phone
   displayed. Those are quoted as they appear, in the same monospace the UI uses
   for raw strings.
"""

from __future__ import annotations

import re

from .corpus import FLAG_CUES, cue_pattern

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
# The address as it appears, with or without a scheme. A message that says
# "settle it at brand.fees.invalid" is still showing you a host.
HOST_RE = re.compile(r"(?:https?://)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)", re.IGNORECASE)
MAX_QUOTE = 118

# Flags whose evidence is the sender line, not a sentence in the body.
IDENTIFIER_FLAGS: frozenset[str] = frozenset(
    {"sender_mismatch", "unknown_sender", "authority_claim"}
)


def _clip(sentence: str) -> str:
    text = " ".join(sentence.split())
    if len(text) <= MAX_QUOTE:
        return text
    cut = text[:MAX_QUOTE].rsplit(" ", 1)[0]
    return cut + "..."


def quote(body: str, handle: str, flag: str, sender: str = "") -> str:
    """The shortest text that shows ``flag``, or "" when there is none."""
    if flag == "no_flags":
        return ""

    if flag in IDENTIFIER_FLAGS:
        # The address if there is one, otherwise the name the phone showed.
        # Both are what the reader actually sees above the message.
        return handle or sender

    if flag == "lookalike_domain":
        for found in HOST_RE.finditer(body):
            host = found.group(1)
            if host.lower().endswith(".invalid"):
                return host
        return ""

    cues = FLAG_CUES.get(flag)
    if not cues:
        return ""

    sentences = [s for s in SENTENCE_SPLIT.split(body) if s.strip()]
    for cue in cues:
        pattern = cue_pattern(cue)
        for sentence in sentences:
            if pattern.search(sentence):
                return _clip(sentence)

    return ""
