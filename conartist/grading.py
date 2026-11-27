"""Deterministic scoring.

The whole point of this module is that it contains no model call. A drill
carries its own answer key, and this file compares the person's action to it.
If the model is wrong, slow, or unavailable, the score is unaffected.
"""

from __future__ import annotations

from dataclasses import dataclass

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

    def public(self) -> dict[str, object]:
        return {
            "outcome": self.outcome,
            "score": self.score,
            "expected": list(self.expected),
            "flags": [{"id": f, "text": FLAGS.get(f, f)} for f in self.flags],
            "lessons": list(self.lessons),
            "summary": self.summary,
        }


def _summary(drill: Drill, outcome: str) -> str:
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
    return "Not quite. Read the warning signs below and try the next one."


def grade(drill: Drill, action: str) -> Verdict:
    """Score one action against one drill's answer key."""
    if action not in ACTIONS:
        raise ValueError(f"unknown action: {action!r}")

    if action in HARMFUL_ACTIONS:
        outcome, score = HARMFUL, 0
    elif action in drill.safe_actions:
        outcome, score = CORRECT, 1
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
        summary=_summary(drill, outcome),
    )
