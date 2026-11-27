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

## D4 — Managed OpenRouter connector rather than a bring-your-own key (2026-11-27)

The submission must use at least one Sprites connector. Managed OpenRouter needs
no new account and no key handling, and the spend is cents. A BYOK connector
would mean a provider key crossing a chat log and living in an org database for
a weekend demo.

## D5 — Standard library only (2026-11-27)

No framework, no pip install, no lockfile drift. The server is
`http.server`, storage is `sqlite3`, the model call is `urllib`. A cold Sprite
wake starts serving in milliseconds, and there is nothing to break on the
morning of a deadline.

## D6 — Keep the demo URL private until submission (2026-11-27, owner's call)

Competitors can read a public URL. The trade-off accepted: judges only see the
recorded demo until the link is opened at submission time. Revisit at submission.

## D7 — One page, six actions, no accounts (2026-11-27)

A judge must reach a graded answer in under 20 seconds. Anything that asks them
to sign up, confirm an email, or configure a person first is a demo that dies at
the fold.
