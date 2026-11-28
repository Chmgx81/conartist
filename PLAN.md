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
- Measurement on one real person, 21 drills on the live Sprite: 19 correct,
  0 harmful, 2 false alarms on genuine messages, first ten 90% and last ten
  90%. The run took 66 minutes with two long breaks, so it is one person, one
  evening, not one sitting.
- Bug found by that run and fixed: a rejected model sample wiped the connector
  cache, so the header fell back to "Code only" and later misses reported no
  drill being written. `complete()` no longer forgets the endpoint on a failed
  completion, and one person cannot have two drills written at once.

- Demo video recorded, 49 seconds: live Sprite, a labelled deliberate miss, the
  drill the agent wrote from it, the log line, and the number.
- Sprite URL is public; the repo flips public at submission.

## Order of work

1. Play 10 drills cold, record the score, read the lessons, play 10 new ones.
2. Record the demo against the live Sprite: one drill, one wrong answer with
   the quoted evidence, the targeted drill it wrote, one scheduler log line,
   the score.
3. Publish the repo, write the post, submit.

## Demo, shot by shot (target 80 seconds)

| Time | On screen | What it proves |
|---|---|---|
| 0–6s | Title, one line: "It scams your mother so real scammers can't." | The idea in one sentence |
| 6–12s | Type a name, press Start, the first message arrives. | One graded answer in seconds, no signup |
| 12–30s | Answer one message the way a hurried person would. On the scam, answer wrong **and say so out loud**: "I'm answering this one wrong on purpose, so you can see what happens after a miss." | What the person does |
| 30–42s | Verdict is already there: the sentence that carries the fee is marked, the host is named, the rail quotes both. | Grading is code, and it points at evidence |
| 42–58s | "Writing a new drill from this miss", then the next message arrives labelled **Written for … — New wording of the … trick you just missed.** | The agent noticed, and wrote for this person |
| 58–68s | One genuine message, answered correctly. | Not everything is an attack |
| 68–74s | Terminal: `sprite exec -s conartist -- tail -3 /.sprite/logs/services/conartist.log`, then `ls /home/sprite/data`. | It runs on a Sprite, the model comes through a connector, the curriculum is on disk |
| 74–80s | The number: 21 drills, 19 right, 0 money lost, 2 false alarms. Under it: one person, one evening. | A number and its limit in the same frame |

Rules for the recording: no cuts inside a verdict, no voice-over claiming more
than the screen shows, the deliberate miss is said out loud and never staged as
being fooled, and the private URL is never typed on camera. If the agent's
written drill does not arrive within ten seconds (the model sometimes writes
something the validator throws away), miss the next scam again — that is the
real behaviour, so keep it on camera rather than cutting.

## Cut on purpose

- Accounts, login, multi-user separation.
- Email or SMS delivery of drills. The demo is the web page.
- A real control group for the before/after number. It is one person, and the
  write-up says so.
