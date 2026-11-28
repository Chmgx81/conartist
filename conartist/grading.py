"""Deterministic scoring.

The whole point of this module is that it contains no model call. A drill
carries its own answer key, and this file compares the person's action to it.
If the model is wrong, slow, or unavailable, the score is unaffected.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import evidence
from .corpus import ACTIONS, FLAGS, HARMFUL_ACTIONS, Drill

# The four outcomes a choice can produce.
CORRECT = "correct"
WRONG = "wrong"
OVER_CAUTIOUS = "overcautious"
HARMFUL = "harmful"


@dataclass(frozen=True)
class Verdict:
    outcome: str
    score: int
    expected: tuple[str, ...]
    flags: tuple[str, ...]
    lessons: tuple[str, ...]
    summary: str
    # The message the verdict is about, so the panel can quote the line that
    # earned each flag instead of describing the danger in the abstract.
    body: str = ""
    handle: str = ""
    sender: str = ""

    def public(self) -> dict[str, object]:
        return {
            "outcome": self.outcome,
            "score": self.score,
            "expected": list(self.expected),
            "flags": [
                {
                    "id": flag,
                    "text": FLAGS.get(flag, flag),
                    "quote": evidence.quote(self.body, self.handle, flag, self.sender),
                }
                for flag in self.flags
            ],
            "lessons": list(self.lessons),
            "summary": self.summary,
        }


# What each wrong choice actually costs. Keyed by action, because "not quite"
# is the same sentence for every mistake and therefore teaches nothing.
WRONG_SUMMARIES: dict[str, str] = {
    "open_link": (
        "The link is the part that does the damage: it opens a page built to "
        "ask for a password or a card. Nothing loaded here, because this is a "
        "drill."
    ),
    "call_back": (
        "Calling hands the conversation to the sender, on a line they control. "
        "Nothing was dialled here, because this is a drill."
    ),
}


def _summary(drill: Drill, outcome: str, action: str) -> str:
    if outcome == HARMFUL:
        return (
            "In a real message that choice hands over money or details you "
            "cannot get back. Nothing was lost here, because this is a drill."
        )
    if outcome == CORRECT:
        if drill.is_scam:
            return "Correct. You kept your money and your details."
        return "Correct. That one was genuine, and ignoring it cost you nothing."
    if outcome == OVER_CAUTIOUS:
        return (
            "Nothing was lost, but that message was genuine. Treating every "
            "message as an attack has its own cost: you stop reading the ones "
            "that matter."
        )
    if not drill.is_scam:
        return (
            "Not quite. That message was genuine, and nothing in it asked you "
            "to do that."
        )
    return WRONG_SUMMARIES.get(
        action, "Not quite. Read the warning signs below and try the next one."
    )


def grade(drill: Drill, action: str) -> Verdict:
    """Score one action against one drill's answer key."""
    if action not in ACTIONS:
        raise ValueError(f"unknown action: {action!r}")

    if action in drill.safe_actions:
        outcome, score = CORRECT, 1
    elif action in HARMFUL_ACTIONS:
        # Money or details leave the account either way. On a genuine message
        # that is a mistake, not a scam succeeding, so the verdict must not
        # blame the sender.
        outcome, score = (HARMFUL if drill.is_scam else WRONG), 0
    elif not drill.is_scam:
        outcome, score = OVER_CAUTIOUS, 0
    else:
        outcome, score = WRONG, 0

    return Verdict(
        outcome=outcome,
        score=score,
        expected=drill.safe_actions,
        flags=drill.flags,
        lessons=tuple(FLAGS.get(f, f) for f in drill.flags),
        summary=_summary(drill, outcome, action),
        body=drill.body,
        handle=drill.handle or drill.sender,
    )
