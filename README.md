# Con Artist

**It scams your mother so real scammers can't.**

A trainer that runs scam drills against your family, grades the answer with
code, and writes the next message from whatever fooled them. It lives on a
Sprite, so the curriculum survives between visits: it remembers what worked on
Tuesday, writes new wordings on a timer, and costs nothing while idle. The
agent's own writing is the exception: at most twenty-four generation attempts a
day, and a coach explanation is cached per answer.

**Verify it in sixty seconds:** open https://conartist-b63gb.sprites.app, type
a name, answer one message. Answer a scam wrongly and the agent writes you a
new wording of that trick. No signup, no install. The grader is code, and the
tests run with `pip install -e '.[test]' && python3 -m pytest`.

Built for the Fly.io Hacksgiving hackathon, November 2026. The agent runs on a
Sprite, and every model call goes through one Sprites connector (bring-your-own
OpenRouter key) so no provider key exists on the machine.

Demo video, 59 seconds, recorded on the live Sprite:
https://github.com/Chmgx81/conartist/releases/download/demo/conartist-demo.mp4

Post announcing it, tagging @flydotio:
https://x.com/chmdiVuln/status/2127147950262333487

---

### Where this sits in a crowded week

Most "agent security" entries this week put the *agent* in the scam: a
throwaway Sprite takes the hit, and you read the report. That is a good
product. It is also the half of the problem that does not need help — the
person who actually receives the text still gets fooled, and a report they
read once does not change that.

Con Artist trains the person. The agent's job is to write the next message
that will land on them, and code's job is to mark, exactly, which sentence
they should have noticed.

## The problem, in one paragraph

Scam-awareness training in most households happens once, badly. Someone
forwards a warning, everyone nods, and the next message with the right urgency
gets through. The failure is not knowledge, it is rehearsal. A person who has
never practised doing *nothing* under time pressure will click the link.

## What it does

1. You name a family member. That is the only setup.
2. The app shows one message at a time — a redelivery fee, a bank alert, a
   "new number" from a child, a refund, a job offer, a failed subscription —
   and six actions.
3. You answer. Code scores it against an answer key written when the message
   was created, then marks the exact sentence that carried each warning sign.
4. Categories that fooled you come back more often. Two correct answers in a
   row raise the difficulty for that category.
5. One message in six is genuine. Reporting a real appointment reminder is a
   failure too, because a person who treats everything as an attack stops
   reading the messages that matter.
6. After a miss, the agent writes a new wording of that same trick and serves
   it to that person once, labelled with why it exists.

## Why this needs a Sprite and not a request handler

A drill engine is not a request. It is a curriculum that has to be:

- **On a timer.** `conartist/scheduler.py` wakes every six hours, finds thin
  drill slots, and asks the model for a new wording. That work happens with
  nobody on the page.
- **Stateful across weeks.** SQLite on the Sprite's ext4 disk holds every
  answer per person. A cold wake restores it exactly.
- **Free between visits.** Idle Sprites are not billed for compute, so a
  family's trainer can sit there for a month. The scheduled writes and the
  coach still spend the connector's credits, which is why there is a ceiling.
- **Mine, not a SaaS's.** A record of which family member falls for which scam
  is not something to hand to an ad company.
- **Credential-free.** The model is reached through a Sprites connector, so no
  provider key exists anywhere on the Sprite.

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
forwarded and clicked. Every card is labelled *simulation* in the UI, and the
generated-drill validator rejects any other host.

## Run it

No dependencies. Python 3.11 or newer.

```sh
python3 -m conartist.app          # http://localhost:8080
```

Then open the page, type a name, and answer. Progress is stored in
`data/conartist.db`.

Optional: connect a model and the coach writes its own explanations, while the
scheduler writes new drills. Without it, the hand-written lessons are shown, the
scheduler logs that it has nothing to do, and scoring is identical.

The connector is discovered by name, so the exact setup matters. This is the
one running on the live Sprite:

1. In the Sprites dashboard, open the org that owns the Sprite → **Connectors**
   → **Add connection**, and create a **custom API** connector pointed at
   OpenRouter with your own key.
2. Grant it to this Sprite by name prefix: `conartist`.
3. Allow the two paths the app calls: `/chat/completions` and `/models`. The
   version segment lives in the connector's base URL, so it is not repeated in
   the route.

The managed OpenRouter connector was tried first and answers 403, because its
prepaid balance is empty. A trainer cannot ask a judge to top up an account, so
this runs on a bring-your-own-key connector. A connector Sprites ships for a
provider keeps `/v1` in its routes instead; `model.py` carries both and picks by
provider type, which is why a rotated connector keeps working.

Nothing is written to disk: the gateway attaches the credential on every call,
and `conartist/model.py` only ever holds the connector's gateway URL.

Check it from inside the Sprite. The code sits in `/home/sprite/app`, so the
`cd` is part of the command:

```sh
sprite exec -s conartist --no-stdin -- bash -lc 'cd /home/sprite/app && python3 -m conartist.model'
```

```
openrouter: https://api.sprites.dev/v1/gateway/openrouter/<connection>
chosen: openai/gpt-4o-mini
```

The dashboard path above is the one that was used. Creating it from the API
needs the same three things, and the connector type matters: a custom API
connector carries the provider's base URL, which is why its routes have no
`/v1` segment. `conartist/model.py` picks the routes from the connector type,
so both kinds work once they are granted to this Sprite.

## Deploy to a Sprite

```sh
sprite create -o <org> conartist
./scripts/deploy.sh conartist
```

The service runs `run.sh`, which starts the web server on port 8080 plus the
scheduler thread. Logs:
`sprite exec -s conartist -- tail -f /.sprite/logs/services/conartist.log`.

## Checks

```sh
uv run --with pytest --python 3.13 pytest
uv run --with ruff --python 3.13 ruff check .
uv run --with mypy --python 3.13 mypy
```

227 tests. They cover the grader, the drill selector, the HTTP surface, the
threading model, connector discovery, and every rule that decides whether a
model-written drill is allowed to exist.

## Measuring it, honestly

`scripts/measure.py` drives the running app over HTTP and asks a person to play
ten drills cold, then ten more after reading the lessons. It prints the tally
and the method. The table below is a separate run: twenty-one drills answered
by one person in the browser, not by the script. It will happily print a worse score after the lessons; it is a
measurement, not a demo.

What it does **not** do: a control group, a second sitting, or more than one
person. The second half is also harder by design, because two correct answers
in a category raise its level. So the number understates improvement rather
than flattering it.

### The one run, as it happened

One person — me, naming the profile **Mum** and answering as her — 21 drills on
the live Sprite, over 66 minutes with two breaks in it: one evening, not one
sitting.

| | |
|---|---|
| Graded correct | 19 of 21 |
| Money or codes given away | 0 |
| Genuine messages refused | 2 |
| First ten, then last ten | 90% → 90% |

No improvement, and none is claimed: I was already careful, and the two errors
were the *other* failure — both were real messages (a parcel
confirmation, a clinic reminder) treated as attacks. A trainer that only
taught suspicion would have called that run perfect. That is the finding worth
more than a rising line.

## Layout

| Path | What it holds |
|---|---|
| `conartist/corpus.py` | The hand-written messages, their red-flag vocabulary and cue words |
| `conartist/grading.py` | Scoring. No model call, no network |
| `conartist/evidence.py` | The sentence that carries each warning sign |
| `conartist/drills.py` | Which drill comes next |
| `conartist/store.py` | SQLite: profiles, answers, generated drills |
| `conartist/generate.py` | The model writes, code accepts or rejects |
| `conartist/scheduler.py` | The part that acts without you |
| `conartist/model.py` | Connector discovery and one chat call |
| `conartist/app.py` | The HTTP surface and the page handler |
| `web/` | The interface. No framework, no build step, no innerHTML |

## Limitations, stated plainly

- The corpus is written for an international English-speaking reader: dollars,
  euros and pounds, invented brands, no local institution. The patterns travel;
  the details do not.
- The evidence is my own before/after score. I named the profile "Mum" and
  answered as her, so it measures whether a careful builder still slips on
  messages he has not seen — not whether a real parent improves. It is not a
  study and there is no control group.
- That run produced no scam miss, so the written-drill mechanic — the part the
  product is for — never fired once. The demo answers a scam wrongly on
  purpose and labels it on screen, because waiting for a real relative to be
  fooled on camera is neither honest nor available.
- Difficulty is a three-level ladder over a fixed set of categories, not an
  adaptive model of any individual.
- The coach's wording depends on the model; the grade never does.
- A generated drill inherits its template's warning signs and safe actions, and
  the validator checks that the words carrying each sign are present. It does
  not check that the rewrite means the same thing. A model that used the right
  words in the wrong sentence would pass, so the claim is "code grades every
  lesson I wrote", not "code grades every sentence a model wrote".
- The generated-number check rejects nine or more digits unless they contain
  000. That is a pattern, not a numbering-plan check: it stops a dialable
  number, it does not prove one is reserved for fiction.
- Profiles are protected by a name and nothing else. For the hackathon this
  instance is public, so treat it as a demo: a real family should run their own
  Sprite with URL auth on, not this one.
- It teaches recognition, not resistance to a conversation. A drill is one
  message; a real scammer gets a second turn.
