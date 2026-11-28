# Plan

## Goal

Win the Fly.io Hacksgiving hackathon (Nov 23–29, 2026). Submission: public code
link, a demo, a 1–2 sentence description, and a public post tagging @flydotio.
Deadline midnight PST Sunday Nov 29 = **09:00 WAT Monday Nov 30**.

Judging rewards: one narrow thing that works end to end, one moment a judge
remembers, a sponsor primitive that carries weight, one measured number, and a
limitation named before anyone asks.

## What Con Artist is

Scam drills for your family: the agent picks a message, the person answers, code
grades it, weak categories come back more often, and a scheduler writes fresh
wordings on a timer. The Sprite holds the curriculum between visits.

## Status

Done:

- Drill corpus: 8 categories × 3 difficulty levels + 5 genuine controls (63
  drills), international in currency, names and institutions, each with an
  exact answer key.
- Deterministic grader, adaptive selection, SQLite persistence.
- Evidence rail: each warning sign quotes the sentence that carries it.
- Targeted drills: after a miss the agent writes one new wording for that
  person, served once and labelled with the reason.
- HTTP surface, browser UI, no dependencies, 211 tests, ruff + mypy strict.
- Model-written drill variants behind a code validator.
- Scheduler that stocks thin slots and answers misses on a six-hour timer.
- Deployed to Sprite `conartist` (service + run.sh), database at
  `/home/sprite/data/conartist.db`.
- BYOK OpenRouter connector working end to end from inside the Sprite: one
  accepted generated drill and one coach reply, both live.
- Interface rebuilt as a single light column (D13): sample message on arrival,
  marked sentences on answer, verdict scrolled into view, no webfonts.
- Field research written up in `RESEARCH.md`, including the three claims that
  the evidence does not support.

Open:

- Before/after measurement on one real person, for the demo's one number.
- Demo video (under 90 seconds).
- Private repo pushed; flip both the repo and the Sprite URL public at
  submission.

## Order of work

1. Play 10 drills cold, record the score, read the lessons, play 10 new ones.
2. Record the demo against the live Sprite: one drill, one wrong answer with
   the quoted evidence, the targeted drill it wrote, one scheduler log line,
   the score.
3. Publish the repo, write the post, submit.

## Demo, shot by shot (target 80 seconds)

| Time | On screen | What it proves |
|---|---|---|
| 0–7s | Title, one line: "It scams your mother so real scammers can't." | The idea in one sentence |
| 7–22s | Type "Mum", start, first message arrives. Choose **Open the link**. | One graded answer in 15 seconds, no signup |
| 22–34s | Verdict: the sentence about the fee is highlighted, the host is marked, the rail names both. | Grading is code, and it points at evidence, not a lecture |
| 34–50s | Answer two more. One correct, one on a genuine message. | Not everything is an attack |
| 50–64s | A new message arrives with **Written for Mum — New wording of the family in trouble trick you just missed.** | The agent noticed, and wrote for this person |
| 64–74s | Terminal: `sprite exec -s conartist -- tail -3 /.sprite/logs/services/conartist.log`, then `ls /home/sprite/data`. | It runs on a Sprite, the model comes through a connector, the curriculum is on disk |
| 74–80s | The before/after number, and "one person, one sitting" under it. | A number and its limit in the same frame |

Rules for the recording: no cuts inside a verdict, no voice-over claiming more
than the screen shows, and the private URL is never typed on camera.

## Cut on purpose

- Accounts, login, multi-user separation.
- Email or SMS delivery of drills. The demo is the web page.
- A real control group for the before/after number. It is one person, and the
  write-up says so.
