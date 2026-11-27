# Con Artist

**It scams your mother so real scammers can't.**

A trainer that runs scam drills against your family, grades the response with
code, and gets harder as they improve. It lives on a Sprite so the curriculum
survives between visits: the Sprite remembers what fooled your mother last
Tuesday, writes fresh messages on a timer, and costs nothing while idle.

Live demo (private during the build): https://conartist-b63gb.sprites.app

---

## The problem, in one paragraph

Scam-awareness training in most households happens once, badly: someone
forwards a warning on WhatsApp, everyone nods, and the next message with the
right urgency gets through. The failure is not knowledge, it is rehearsal. A
person who has never practised clicking *nothing* under time pressure will
click the link.

## What it does

1. You name a family member. That is the only setup.
2. The app shows one message at a time — delivery fees, bank alerts, a "new
   number" from a child, a refund, a job offer — and six actions.
3. You answer. Code scores it against an answer key written when the message
   was created, then shows the warning signs that mattered.
4. Categories that fooled you come back more often. Two correct answers in a
   row raise the difficulty for that category.
5. One in six messages is genuine. Reporting a real appointment reminder is a
   failure too, because a person who treats everything as an attack stops
   reading the messages that matter.

## Why this needs a Sprite and not a request handler

A drill engine is not a request. It is a curriculum that has to be:

- **On a timer.** `conartist/scheduler.py` wakes every six hours, finds thin
  drill slots, and asks the model for a new wording. That work happens with
  nobody on the page.
- **Stateful across weeks.** SQLite on the Sprite's ext4 disk holds every
  answer per person. A cold wake restores it exactly.
- **Free between visits.** Idle Sprites are not billed for compute, so a
  family's trainer can sit there for a month.
- **Mine, not a SaaS's.** A record of which family members fall for which scam
  is not something to hand to an ad company.
- **Credential-free.** The model is reached through a Sprites connector, so no
  provider key exists anywhere on this machine.

## How the model is used, and what it is not allowed to do

The model is a **writer**, never a judge.

- It writes new wordings of templates a human already wrote. The template
  carries the category, the difficulty and the list of red flags, so the answer
  key is fixed before the model is called.
- It writes the two-sentence explanation after a wrong answer. It is given the
  verdict that code already reached.
- Every generated message passes `conartist/generate.py:check()` before it is
  stored. A body with a real-looking link, a real-looking phone or account
  number, the wrong length, or missing the cue for its own red flag is thrown
  away and the hand-written drill is used instead.

The safety property: **every link in this corpus ends in `.invalid`**, a
top-level domain reserved by RFC 2606 that can never resolve. A drill cannot be
forwarded and clicked. Every card is labelled *simulated* in the UI.

## Run it

No dependencies. Python 3.11 or newer.

```sh
python3 -m conartist.app          # http://localhost:8080
```

Then open the page, type a name, and answer. Progress is stored in
`data/conartist.db`.

Optional: connect a model through the Sprites gateway and the coach writes its
own explanations; without it, the hand-written lessons are shown and scoring is
identical.

## Deploy to a Sprite

```sh
sprite create -o <org> conartist
./scripts/deploy.sh conartist
```

The service runs `run.sh`, which starts the web server on port 8080 plus the
scheduler thread. Logs: `sprite exec -s conartist -- tail -f /.sprite/logs/services/conartist.log`.

## Checks

```sh
uv run --with pytest --python 3.13 pytest
uv run --with ruff --python 3.13 ruff check .
uv run --with mypy --python 3.13 mypy
```

149 tests. They cover the grader, the drill selector, the HTTP surface, the
threading model, and every rule that decides whether a model-written drill is
allowed to exist.

## Layout

| Path | What it holds |
|---|---|
| `conartist/corpus.py` | The hand-written messages and their red-flag vocabulary |
| `conartist/grading.py` | Scoring. No model call, no network |
| `conartist/drills.py` | Which drill comes next |
| `conartist/store.py` | SQLite: profiles, answers, generated drills |
| `conartist/generate.py` | The model writes, code accepts or rejects |
| `conartist/scheduler.py` | The part that acts without you |
| `conartist/model.py` | Connector discovery and one chat call |
| `conartist/app.py` | The HTTP surface and the page handler |

## Limitations, stated plainly

- The corpus is Nigerian-context (naira, BVN, local banks and couriers). The
  patterns generalise; the currency and institutions do not.
- The evidence is one person's before/after score, not a study. There is no
  control group.
- Difficulty is a three-level ladder over a fixed set of categories, not an
  adaptive model of any individual.
- The coach's wording depends on the model; the grade never does.
- Profiles are protected by a name and nothing else, so this is a family
  trainer on a private URL, not a multi-tenant service.
