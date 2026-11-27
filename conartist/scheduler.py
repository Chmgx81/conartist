"""The part that acts without you.

Everything above this file reacts: a person opens the page, answers, gets
scored. This file is the agent. On a timer it looks at which drill slots are
thin, asks the model for a fresh wording of a template it already trusts, keeps
the result only if the code accepts it, and writes it to the database on the
Sprite's disk.

That is the job a request handler cannot do. It has to exist between visits,
remember what it wrote last week, and cost nothing while nobody is looking.
"""

from __future__ import annotations

import argparse
import logging
import random
import sqlite3
import time

from . import generate, model, store
from .corpus import CATEGORY_LABELS, VARIANTS, Drill

log = logging.getLogger("conartist.scheduler")

# How many stored wordings a category needs before the scheduler leaves it be.
TARGET_PER_SLOT = 1

# A slot is one category at one difficulty.
SLOTS: tuple[tuple[str, int], ...] = tuple(
    (category, level)
    for category in CATEGORY_LABELS
    if category != "genuine"
    for level in (1, 2, 3)
)

DEFAULT_INTERVAL_SECONDS = 6 * 60 * 60


def thin_slots(
    conn: sqlite3.Connection, target: int = TARGET_PER_SLOT
) -> list[tuple[str, int]]:
    """Slots that hold fewer than ``target`` stored wordings."""
    counts: dict[tuple[str, int], int] = {}
    for drill in store.load_variants(conn):
        slot = (drill.category, drill.level)
        counts[slot] = counts.get(slot, 0) + 1
    return [slot for slot in SLOTS if counts.get(slot, 0) < target]


def top_up(
    conn: sqlite3.Connection, limit: int = 3, rng: random.Random | None = None
) -> list[Drill]:
    """Write up to ``limit`` new drills. Returns the ones that were accepted."""
    if not model.available():
        log.info("no model connector, nothing generated")
        return []

    rng = rng or random.Random()  # noqa: S311 - variety, not secrets
    accepted: list[Drill] = []

    for category, level in thin_slots(conn):
        if len(accepted) >= limit:
            break
        templates = [
            d
            for d in VARIANTS
            if d.category == category and d.level == level and d.is_scam
        ]
        if not templates:
            continue

        new_drill = generate.from_template(rng.choice(templates))
        if new_drill is None:
            log.warning("model output rejected for %s level %s", category, level)
            continue

        if store.save_variant(conn, new_drill):
            accepted.append(new_drill)
            log.info("stored %s for %s level %s", new_drill.key, category, level)

    return accepted


def run_forever(interval: float = DEFAULT_INTERVAL_SECONDS) -> None:
    """Keep the drill shelf stocked. Safe to start on every boot."""
    while True:
        try:
            top_up(store.thread_conn())
        except Exception:  # noqa: BLE001 - the trainer must survive its own agent
            log.exception("scheduled generation failed")
        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate new drills on a timer.")
    parser.add_argument(
        "--once",
        action="store_true",
        help="run a single pass and exit, instead of looping",
    )
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--interval", type=float, default=DEFAULT_INTERVAL_SECONDS)
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    conn = store.thread_conn()

    if args.once:
        produced = top_up(conn, limit=args.limit)
        log.info(
            "%s new drills, %s stored in total",
            len(produced),
            store.variant_count(conn),
        )
        return

    log.info("scheduler running every %.0fs", args.interval)
    run_forever(args.interval)


if __name__ == "__main__":
    main()
