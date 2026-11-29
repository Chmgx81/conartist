# Decisions

## D1 — Build a scam-drill trainer, not an agent sandbox (2026-11-27)

The containment/airlock idea was already shipped by three entrants (prae,
Cupbearer, Canary) and sits in a lane with roughly ten guardrail entries. Scam
*training* had zero entries in a scan of about 75 public submissions. A judge
compares ideas against what else is in front of them, so an empty lane is worth
more than a slightly better version of a crowded one.

## D2 — Code grades, the model never does (2026-11-27)

Every drill carries its own answer key inside `corpus.py`. Scoring is a pure
function with no network call. A model that is slow, unavailable, or wrong
cannot change a score, and a judge cannot accidentally "pass" by being charming
to the grader. This also makes the safety story simple: the model can only
re-word.

## D3 — Every link ends in `.invalid` (2026-11-27)

The training corpus is full of messages that ask you to click. If those links
could resolve, the product would be a phishing kit with a scoreboard. RFC 2606
reserves `.invalid` precisely for this: it can never resolve. The generated-drill
validator rejects any other host, so the property holds for model output too.

## D4 — A `custom_api` connector in front of OpenRouter (2026-11-27)

The submission must use at least one Sprites connector. The first plan was the
managed OpenRouter connector described in the Sprites docs, but `openrouter` is
not among the 57 providers this org can connect (checked with
`GET /v1/gateway/list` from inside the Sprite), so there is nothing managed to
enable.

Chosen instead: a `custom_api` connector named `openrouter`, base URL
`https://openrouter.ai/api/v1`, which wraps the key the owner already holds. It
is still a real connector: the credential lives in the org, the Sprite only ever
sees the gateway URL, and rotating the key touches one place. Discovery in
`model.py` matches on the connector name, not on the provider, because a custom
connector reports `provider: custom_api`.

Rejected: Ollama (no account, and free accounts report 402), and any new
provider signup (time and money for no judging benefit).

## D5 — Standard library only (2026-11-27)

No framework, no pip install, no lockfile drift. The server is
`http.server`, storage is `sqlite3`, the model call is `urllib`. A cold Sprite
wake starts serving in milliseconds, and there is nothing to break on the
morning of a deadline.

## D6 — Keep the demo URL private until submission (2026-11-27, owner's call)

Competitors can read a public URL. The trade-off accepted: judges only see the
recorded demo until the link is opened at submission time. Revisit at submission.

**Resolved 2026-11-29:** the URL was opened when the entry was posted, and it
stays public. The README says this instance is a demo, not a family's trainer.

## D7 — One page, six actions, no accounts (2026-11-27)

A judge must reach a graded answer in under 20 seconds. Anything that asks them
to sign up, confirm an email, or configure a person first is a demo that dies at
the fold.

## D8 — The corpus is international, not local (2026-11-28)

First draft was written for a Nigerian reader: naira amounts, local banks. That
would have made the product look like a personal tool and halved the audience a
judge can picture using it. Rewritten around dollars, euros and pounds, invented
brands (Northline Express, Meridian Bank, St Mary's Clinic), and international
names and numbers. The patterns are what travel — a redelivery fee, a "new
number" from a child, a refund that needs a card — so the details are the only
thing that had to change. Handles use reserved `000` blocks and fictional
country-appropriate numbers, so no drill points at a real subscriber.

## D9 — A miss earns one drill written for that person (2026-11-28)

The scheduler already wrote new wordings on a timer. The stronger signal is the
answer: a miss is evidence about one learner. After a wrong or harmful answer the
agent writes one new wording of the same category and level, the store marks it
`target_drill` with the `reason`, and selection serves it before anything else,
exactly once.

Bounds, because this spends money: only one targeted drill waits per person, only
scams trigger it (a genuine message teaches nothing to write), and the write runs
on a background thread so the grade is never delayed. If the model is not
available, nothing is promised and nothing is spent — the UI badge only appears
when a connector was already known.

## D10 — No multi-turn scammer mode (2026-11-28)

Tempting, and wrong for this entry. A conversational scammer would move the
product into an open-ended chat demo where the grade becomes a judgement call and
the model's text becomes the product. The centrepiece stays a deterministic
action against a fixed answer key. Realism is bought in the message craft and the
presentation instead: a phone frame, the sender's address, a timestamp, and an
evidence rail that quotes the sentence rather than summarising it.

## D11 — Three voices, and a thread that was already running (2026-11-28)

The type rule here is superseded by D13. The thread, the numbering, and the dead
composer still hold.

The first UI read as generated: three numbered feature bullets, mono uppercase
eyebrow labels, cold grey, a message floating in a card. All of that is the
house style of a landing page nobody remembers.

Replaced with one rule: the type tells you what kind of thing you are reading.
Serif is the voice speaking to you — the headline, the verdict, the quoted
sentence. Sans is instruction. Mono is machine data only: timestamps, hosts,
counts. Nothing is numbered unless the number is an answer to something, so the
`01 02 03` markers are now only the evidence list, where they match marks in the
message, and the keycaps on the six actions, which are the keyboard shortcuts.

The phone now shows a thread that already existed: an ordinary message from the
same sender, a `Yesterday` divider, then the drill. A message that arrives out of
nowhere is a card; a message in a thread is a phone. The composer at the bottom
is a prop and never accepts typing — the answer is always one of the six
actions, and the field says so.

## D12 — The connector is a bring-your-own-key OpenRouter one (2026-11-28)

The managed OpenRouter connector that comes with the org was enabled first, and
it answers 403: its prepaid balance is empty. A trainer cannot ask a judge to
top up an account, so the connector is a BYOK one instead, created through the
Connectors API with the org token the CLI already stores. The key never touches
the Sprite and never enters this repository; the gateway attaches it per call,
and discovery still matches the connector by provider name, so a rotated
connector keeps working.

Two things that only surfaced when a real connector existed:

- The gateway route is a property of the connector type. A connector Sprites
  ships for a provider keeps the version segment (`/v1/chat/completions`); a
  custom API connector has that segment in its base URL, so its route is
  `/chat/completions`. `model.py` now carries both and picks by provider, with
  a test for each.
- Most model output was rejected at first, and the prompt was the reason: it
  showed the template as `SENDER: ... MESSAGE: ...`, so the model answered in
  that shape; it named red flags by internal id, so the model could not know
  which words would carry them; and its link example rendered as
  `pay-.invalid`. After the rewrite, nine of ten samples pass the checks and
  the one that fails fails for a real reason (a missing misspelling cue).

## D13 — The page is a worksheet, not a landing page (2026-11-28)

The second UI was built before there was any evidence about the field, and it
showed: a dark editorial page that looked like a manifesto, a headline about
confidence tricks rather than about the person holding the phone, and a sample
message that could not be read because it sat behind the fold of a dark page.
The owner's verdict was blunt and correct — it was not easy to understand.

What replaced it, and why:

- **One column, 560px, light.** Warm off-white ground, a white card for the
  message. A phone screen in daylight is light, and a worksheet is what this
  actually is. A judge has to understand the product in five seconds, and the
  fastest way to do that is to show the thing itself: a text message, then six
  answers, then a marked response.
- **The headline states the mechanic, not the metaphor.** "Your family gets the
  text. You answer it." The old one described the scam industry to a visitor who
  had not yet seen a single drill.
- **Two voices.** Sans for every human word, mono for machine facts. The serif
  is gone, and with it 67 KB of webfont, a preload, four routes in the server,
  and the fallback mismatch that a judge's machine would have seen. A single
  16px logotype does not justify any of that. The hook mark carries the identity.
- **The marked page is the whole idea.** After an answer, the rest of the
  message steps back to grey and only the flagged sentences stay in ink, with
  small superscript numbers that match the numbered evidence list underneath.
  That is the product in one glance: the text was always telling you, and code
  can point at the exact line.
- **One animation per event, 140–300 ms.** The message lands, the rule under the
  verdict draws once, the evidence rows arrive in order. Nothing loops. The
  pending-explain dot is still, because a throb would be decoration on a page
  whose whole claim is that it does not decorate.
- **Every tap ends somewhere visible.** The verdict scrolls into view when it
  would otherwise land below the fold, and the next message scrolls the phone
  back. The worst state this screen can be in is a tap that looks like it did
  nothing.
- **Legibility floor.** No functional text below 11px, and the third ink is
  darkened until the small mono labels clear 4.5:1 on the ground.

One consequence worth recording: the page now has no page-level brand colour and
no display face, so the demo video has to carry the personality instead. That is
the right trade for a five-second comprehension test.

## D14. The demo shows one deliberate miss, said out loud

The twenty-one drill run produced no miss on a scam, so the written-drill
mechanic — the thing the whole product is for — never fired. Waiting for a real
family member to be fooled on camera is not honest and not available before the
deadline, and faking it is worse.

The demo therefore answers one scam wrongly **on purpose, labelled on screen**,
and cuts nothing. The label replaced a voice-over when the take turned out to
be a screen recording: a caption is read in one second and cannot be
paraphrased into a stronger claim. Every training product demos this way; the only
thing that matters is that the caption and the voice say what the hand is doing.

The same run also killed "one person, one sitting": it took 66 minutes with two
long breaks. The number frame says **one person, one evening**, and the card
states that the first ten and the last ten were both 90% — no improvement
claimed, because there was none to claim.

That one person is me, answering as "Mum". A number that reads as *my mother
did this* would be false, so the final frame says "the builder, answering as his
mother" and the README says the same. It is a weaker number than the one a
judge might assume, and it is the true one.

## D15. The demo pauses the recorder while the agent writes, and cuts nothing else

The written drill is the product, and it is a network call to a model through a
Sprite connector. Measured on the live machine, that call takes between two and
forty-six seconds. A minute of a static screen in a one-minute video is not a
demo, and speeding the footage up would be a small lie about how long it takes.

So the take is recorded in two segments. The first ends on the screen that makes
the promise — *Writing a new drill from this miss* — with the verdict, the
marked sentences and the coach note already read. The recorder is stopped, the
page is left alone, and the second segment opens on that same screen, clicks
*Next message*, and shows the drill the log says was written for Dad. The page is
never reloaded and nothing else is cut.

The alternative — miss again on camera when the write is slow — was in the plan
and is worse: the second miss is theatre, and it hides the only number a judge
would want (how long the agent takes). The video states the wait; it just does
not make anyone watch it.

## D16. A public demo gets a ceiling, and stops listing names

The URL is public for the length of a hackathon, and anyone who opens it can
type a name, miss a drill on purpose and make the agent write. That is the
product working, and it is also an open tap on the owner's connector credits.
Three changes, all small:

- **A daily ceiling.** `MAX_WRITES_PER_DAY = 24` in `scheduler.py`. A slot is
  reserved with one `INSERT ... SELECT` against the `writes` table *before* the
  model is called, and the loop stops when the reservation fails. So a rejected
  generation spends its slot, and two requests cannot both take the last one.
  One family needs a handful of new wordings a day; a script that creates
  profiles in a loop gets twenty-four attempts and then nothing. This covers
  generation only: the coach is cached, not counted.
- **The coach remembers.** The same answer explains the same way every time, so
  `coach()` memoises one explanation per drill and action while it is in the
  cache (256 entries, cleared when full). A pair of simultaneous requests can
  still both call the model, and a full cache clears rather than evicting. So
  the coach is bounded in practice, not by a hard count.
- **No profile list.** `GET /api/profiles` returned every name on the machine
  to anyone who asked. Nothing used it: the UI reads a scoreboard by name and
  `scripts/measure.py` creates a profile with the POST route. It is gone.

The generated-number check also had a real hole: `(555) 123-4567` and
`555.123.4567` passed, because the old pattern only saw digits, spaces and
hyphens. Separators are now removed before the digits are counted, so the
punctuation a writer picks cannot hide a number. That is a pattern check, not a
numbering-plan check, and the README says so.
