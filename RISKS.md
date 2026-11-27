# Risks

| # | Risk | Impact | Mitigation |
|---|---|---|---|
| R1 | The `custom_api` connector is not created, or the OpenRouter key stops working mid-demo | No connector → submission does not qualify; no coach text | The key is already verified (models + a chat completion returned 200). `model.py` falls back to a `:free` model on failure, and the product still grades with code. Confirm the gateway end to end before recording. |
| R2 | Judges see a "scam message generator" and read it as a phishing toolkit | Reputation damage, disqualification | `.invalid` links only, code-enforced; every card labelled *simulated*; README states the safety property first; nothing is ever sent to a real person. |
| R3 | Private demo URL means judges only watch the video | Weaker score than a live link | Video shows the full loop including the scheduler log; flip the URL to public at submission unless the owner says otherwise. |
| R4 | The before/after number is one person, one sitting | Weak evidence, easy to attack | State the method and the n=1 limitation in the same breath as the number. Never call it a study. |
| R5 | Generated drills are dull or repetitive (model writes safe, flavourless text) | The "agent writes new drills" claim looks thin | Validator keeps only bodies with the right cues; hand-written corpus remains the floor, so the product never depends on generation quality. |
| R6 | SQLite file grows or corrupts on the Sprite | Lost progress mid-demo | Writes are single-row and committed; a demo reset is `rm data/conartist.db` and restart. |
| R7 | Free plan limits (3 Sprites) exhausted by the leftover `sluice` Sprite | Cannot create more capacity | `sluice` is unused; destroy only with owner permission. |
| R8 | Model latency blocks a request thread during the demo | Judging pause on a wrong answer | 45s timeout, threaded server, and the grade is returned before the coach text is ever needed. |
