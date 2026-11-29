"""Measure one person's before/after on the real app.

This is deliberately a script rather than a number in a slide. It drives the
running app over HTTP, asks the human in the terminal, and prints the tally.
Nothing is simulated: if the person answers badly, the report says so.

What it measures: ten drills answered cold, then ten more after the lessons
that appeared after each of the first ten. That is within-session learning, not
a study. The second half is harder by design, because two correct answers in a
category raise its difficulty, so it understates the learner rather than
flattering them.

Usage:
    python3 scripts/measure.py --base http://localhost:8080
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

PHASE_SIZE = 10


def call(base: str, path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(  # noqa: S310 - base is given on the command line
        base.rstrip("/") + path,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method="POST" if data else "GET",
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        return json.loads(response.read())


def ask(drill: dict, actions: list[dict]) -> str:
    print()
    print(" " + "-" * 66)
    print(f"  FROM: {drill['sender']}")
    print(f"  {drill['body']}")
    print(" " + "-" * 66)
    for index, action in enumerate(actions, 1):
        print(f"  {index}. {action['label']}")
    while True:
        try:
            choice = input("  your answer: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit("stopped")
        if choice.isdigit() and 1 <= int(choice) <= len(actions):
            return actions[int(choice) - 1]["id"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://localhost:8080")
    parser.add_argument("--profile", default="Measure")
    parser.add_argument("--phase-size", type=int, default=PHASE_SIZE)
    args = parser.parse_args()

    actions = call(args.base, "/api/meta")["actions"]

    existing = call(args.base, "/api/stats?profile=" + args.profile)
    if existing["drills"]:
        sys.exit(
            f"profile {args.profile!r} already has {existing['drills']} answers. "
            "Use a fresh name so the first phase is really cold."
        )
    call(args.base, "/api/profiles", {"profile": args.profile})

    tallies: list[dict[str, int]] = []
    previous = None

    for phase in ("before", "after"):
        if phase == "after":
            print("\n  First half done. Keep going - same rules, new messages.\n")
        tally = {"correct": 0, "harmful": 0, "wrong": 0, "overcautious": 0}

        for number in range(1, args.phase_size + 1):
            print(f"\n  [{phase} {number}/{args.phase_size}]")
            # Wait for a drill the agent promised after the last miss, so the
            # measurement sees the same message a learner would.
            drill = call(
                args.base,
                "/api/drill",
                {"profile": args.profile, "exclude": previous, "await_write": True},
            )["drill"]
            previous = drill["key"]
            action = ask(drill, actions)
            result = call(
                args.base,
                "/api/answer",
                {"profile": args.profile, "key": drill["key"], "action": action},
            )
            verdict = result["verdict"]
            tally[verdict["outcome"]] = tally.get(verdict["outcome"], 0) + 1

            print(f"\n  {verdict['summary']}")
            for lesson in verdict["lessons"]:
                print(f"   - {lesson}")
            # The coach is a separate route, and it is what the learner reads
            # after a miss, so the session asks for it the way the page does.
            if verdict["outcome"] != "correct":
                try:
                    explained = call(
                        args.base,
                        "/api/coach",
                        {
                            "profile": args.profile,
                            "key": drill["key"],
                            "action": action,
                        },
                    )
                except urllib.error.HTTPError:
                    explained = {}
                if explained.get("coach"):
                    print(f"\n   coach: {explained['coach']}")

        tallies.append(tally)

    before, after = tallies
    print("\n" + "=" * 68)
    print(f"  profile: {args.profile}")
    print(
        f"  before: {before['correct']}/{args.phase_size} correct, "
        f"{before['harmful']} harmful"
    )
    print(
        f"  after:  {after['correct']}/{args.phase_size} correct, "
        f"{after['harmful']} harmful"
    )
    print("=" * 68)
    print(
        "\n  Method: same app, ten drills cold, then ten more after the lessons.\n"
        "  lesson text shown for each of the first ten. A message can repeat: the\n"
        "  app only guarantees it is not the one already on screen. Difficulty\n"
        "  rises inside a category after two correct answers, so the second half\n"
        "  is harder.\n"
        "  This is one person in one sitting. It is not a study."
    )


if __name__ == "__main__":
    main()
