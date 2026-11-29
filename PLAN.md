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
- HTTP surface, browser UI, no dependencies, 227 tests, ruff + mypy strict.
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
- Measurement on the builder, answering as his mother (profile "Mum"), 21 drills on the live Sprite: 19 correct,
  0 harmful, 2 false alarms on genuine messages, first ten 90% and last ten
  90%. The run took 66 minutes with two long breaks, so it is one person, one
  evening, not one sitting — and the person was the builder, not a parent.
- Bug found by that run and fixed: a rejected model sample wiped the connector
  cache, so the header fell back to "Code only" and later misses reported no
  drill being written. `complete()` no longer forgets the endpoint on a failed
  completion, and one person cannot have two drills written at once.

- Interface pass: one hierarchy a stranger can follow (eyebrow, one sentence
  per line, full-width primary), every state visible (fetching, retrying,
  standing that hides until there is one), and a failed request that says so
  with a way back. Checked at 1280x800 and 390x844, keyboard included.
- Demo video recorded, 59 seconds: live Sprite, one genuine message answered
  right, a labelled deliberate miss, the drill the agent wrote from it, three
  commands inside the Sprite, and the number.
- Sprite URL and the repo are public; the demo is a release asset on the
  repo, so the video link survives even if the Sprite is stopped.
- **Submitted 2026-11-29.** Repo public, post published and tagged @flydotio
  (https://x.com/chmdiVuln/status/2127147950262333487), the Google Form sent
  with the code link, the demo link, the connector answer and the description.

## Order of work (done)

1. Play 10 drills cold, record the score, read the lessons, play 10 new ones.
2. Record the demo against the live Sprite: one drill, one wrong answer with
   the quoted evidence, the targeted drill it wrote, one scheduler log line,
   the score.
3. Publish the repo, write the post, submit.

## Demo, shot by shot (recorded, 59 seconds)

| Time | On screen | What it proves |
|---|---|---|
| 0–4s | The page as a stranger meets it: the idea, the name field, and a real drill already on the phone below. | One screen, no signup, and what a drill is |
| 4–8s | A name is typed, *Begin the first drill*. | Setup is one field |
| 8–14s | A genuine bank message, answered correctly. | Not everything is an attack |
| 14–20s | A scam: $10,000 grant, $100 to claim it. | The corpus |
| 20–30s | Answered wrong, labelled on screen as deliberate. The verdict is already there: three sentences marked, numbered, each with its warning. The coach reads it back, and *Writing a new drill from this miss* appears. | Grading is code, it points at evidence, and the model's job is only the wording |
| 30–40s | The next message is the one the agent wrote: **Written for Dad — New wording of the investment and romance trick you just missed.** | The agent noticed, and wrote for this person |
| 40–46s | That message, caught. *2 of 3 correct, 1 risky answer*. | The loop closes |
| 46–52s | Three commands inside the Sprite: the connector, the log line that names the written drill, the database on disk. | It runs on a Sprite, through a connector, with state |
| 52–59s | The number: 21 drills, 19 right, 0 money lost, 2 false alarms. One person, one evening. | A number and its limit in the same frame |

Rules for the recording: no voice-over claiming more than the screen shows, the
deliberate miss is labelled on screen and never staged as being fooled, and no
URL is typed on camera. The only thing removed is the wait for the model: the
recorder is paused, the page is not reloaded, and the second segment opens on
the same screen the first one ended on (D15).

## Cut on purpose

- Accounts, login, multi-user separation.
- Email or SMS delivery of drills. The demo is the web page.
- A real control group for the before/after number. It is one person, and the
  write-up says so.
