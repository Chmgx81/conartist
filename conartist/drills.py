"""Choosing the next drill.

The agent keeps a per-category record of what has fooled you and re-tests
those categories more often, at a level that rises only after repeated
success. This is the behaviour that needs a persistent computer: it has to
remember Tuesday when it wakes up on Friday.

Drills come from two places: the hand-written corpus in ``corpus.py`` and the
rows the scheduler wrote after the model produced an acceptable new body. Both
carry their own answer key, so selection never depends on a model call.
"""

from __future__ import annotations

import random
import sqlite3
from collections.abc import Mapping

from . import store
from .corpus import BY_KEY, CATEGORY_LABELS, VARIANTS, Drill

# Roughly one drill in six is a genuine message, so the person is tested on
# telling real from fake rather than learning that everything is an attack.
GENUINE_RATE = 0.16

# Two consecutive correct answers in a category raise its level.
STREAK_PER_LEVEL = 2

SCAM_CATEGORIES: tuple[str, ...] = tuple(c for c in CATEGORY_LABELS if c != "genuine")


def level_for(streak: int) -> int:
    """Difficulty for a category, 1 to 3."""
    return max(1, min(3, 1 + streak // STREAK_PER_LEVEL))


def _pool(conn: sqlite3.Connection, category: str, level: int) -> list[Drill]:
    """Every drill for a category at a level, written ones first.

    If the level has nothing yet, fall back to the hardest level below it, so a
    thin category still produces a drill instead of an error.
    """
    candidates = [d for d in VARIANTS if d.category == category]
    candidates += store.load_variants(conn, category)

    for candidate_level in range(level, 0, -1):
        found = [d for d in candidates if d.level == candidate_level]
        if found:
            return found
    return candidates


def _weighted_pick(weighted: list[tuple[str, float]], rng: random.Random) -> str:
    total = sum(weight for _, weight in weighted)
    pick = rng.uniform(0, total)
    for name, weight in weighted:
        pick -= weight
        if pick <= 0:
            return name
    return weighted[-1][0]


def _weights(stats: Mapping[str, store.CategoryStat]) -> list[tuple[str, float]]:
    """Categories that have fooled this person come up more often."""
    weighted: list[tuple[str, float]] = []
    for category in SCAM_CATEGORIES:
        stat = stats.get(category)
        misses = stat.misses if stat else 0
        weighted.append((category, 1.0 + 2.0 * misses))
    return weighted


def choose(
    conn: sqlite3.Connection,
    profile: str,
    rng: random.Random | None = None,
    exclude: str | None = None,
) -> Drill:
    """Pick the next drill for a profile.

    ``exclude`` is the drill currently on screen, so a refresh or a fast
    answer never hands back the same message twice in a row.
    """
    rng = rng or random.Random()  # noqa: S311 - drill variety, not secrets
    stats = store.category_stats(conn, profile)
    previous = exclude or store.last_drill_key(conn, profile)

    # A message the agent wrote for this person goes first, exactly once. This
    # is the visible difference between a fixed quiz and an agent that noticed
    # what fooled them.
    targeted = store.pending_target(conn, profile)
    if targeted is not None and targeted.key != previous:
        return targeted

    if rng.random() < GENUINE_RATE:
        genuine = [d for d in VARIANTS if d.category == "genuine"]
        pool = [d for d in genuine if d.key != previous] or genuine
        return rng.choice(pool)

    weighted = _weights(stats)
    # A category can hold a single drill at the person's level, so one pick can
    # be the message already on screen. Drop that category and draw again.
    while weighted:
        category = _weighted_pick(weighted, rng)
        stat = stats.get(category)
        streak = stat.streak if stat else 0
        pool = _pool(conn, category, level_for(streak))
        fresh = [d for d in pool if d.key != previous]
        if fresh:
            return rng.choice(fresh)
        weighted = [(c, w) for c, w in weighted if c != category]

    remaining = [d for d in VARIANTS if d.key != previous]
    return rng.choice(remaining or list(VARIANTS))


def drill_by_key(conn: sqlite3.Connection, key: str) -> Drill:
    """Resolve an answered drill. Raises KeyError for anything unknown."""
    written = BY_KEY.get(key)
    if written is not None:
        return written

    generated = store.load_variant(conn, key)
    if generated is None:
        raise KeyError(key)
    return generated
