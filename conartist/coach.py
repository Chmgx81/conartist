"""The coach: plain-words feedback on a verdict the code already reached.

The model is a writer here, not a judge. It is handed the verdict and the
warning signs that produced it, and asked to phrase them for a non-technical
reader. If it is unavailable the same lessons are shown without the rewrite,
because they are already stored in the corpus as text.
"""

from __future__ import annotations

from . import model
from .corpus import Drill
from .grading import Verdict

# The coach runs while the person is waiting, so it gets a short leash and no
# free-model retry. The grade is already decided; this text is a nice-to-have.
COACH_TIMEOUT = 6.0

# How the code's outcome reads in a sentence given to the model.
OUTCOME_PHRASES: dict[str, str] = {
    "harmful": "they did what the sender wanted",
    "wrong": "they picked an action that did not help",
    "overcautious": "they treated a genuine message as an attack",
}


def coach(drill: Drill, verdict: Verdict) -> str | None:
    """A short, human explanation of a verdict that code already decided."""
    if verdict.outcome == "correct":
        return None

    reasons = "; ".join(verdict.lessons) or "no warning signs were present"
    prompt = (
        f"A person received this message, shown as {drill.sender!r}:\n\n"
        f"{drill.body}\n\n"
        f"In response, {OUTCOME_PHRASES.get(verdict.outcome, verdict.outcome)}. "
        f"The warning signs that mattered were: {reasons}\n\n"
        "Write two sentences: what this pattern was, and one thing to do "
        "instead next time. Do not repeat the message back."
    )
    return model.complete(prompt, max_tokens=120, timeout=COACH_TIMEOUT, fallback=False)
