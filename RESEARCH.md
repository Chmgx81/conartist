# Hacksgiving field research — for the "Con Artist" decision

Researched 2026-11-28 (UTC evening). Deadline under study: 2026-11-29 23:59 PST.

**Method and its limits (read this first).** All web data came from DeepAPI
(`/v1/search/web`, `/v1/scrape/website`, `/v1/scrape/github/search`,
`/v1/scrape/twitter/search`, `/v1/scrape/youtube/search`). Six distinct
`/v1/search/web` calls with different phrasings were made, plus three GitHub
repository searches, one X/Twitter search, and one YouTube search.

The DeepAPI balance ran out mid-task ($0.0012 left at the end). So:

- **Did not fetch** `https://fly.io/sprites/ecosystem/#connectors/meta` (the connector
  catalog). Connector usage below is read from entries, not from the catalog.
- **Did not fetch** individual community topic pages; I used the forum's
  `search.json` output, which gives title + first-paragraph excerpt only.
- **YouTube search returned nothing relevant** (query `hacksgiving fly.io`
  returned makeup-repair videos; no Hacksgiving demo surfaced). Treat "no
  videos" as *not established*, not as *no videos exist*.
- **UK Action Fraud, Europol, and the academic phishing-training literature
  beyond three papers** were not checked — no budget left. Marked "not found".
- No public submission gallery or list of entries exists as far as I could
  see; the Google Form behind the submit link is not a public list. So entry
  counts below are **lower bounds from search**, not the official roster.

---

## 1. Official rules, judging, prizes, submission

Primary source: <https://fly.io/hacksgiving/> (fetched in full).
Confidence: **high** — this is the organisers' own page, quoted verbatim.

**The two hard requirements** (exact wording):

> "A personal agent that lives on a Sprite: a hardware isolated Linux computer
> that is exactly as persistent or disposable as you want it to be. Your agent
> should also use at least one Sprites connector."

> "- Runs on a Sprite
> - Uses at least one Sprites connector
>
> Other than those two elements, the world is your oyster"

**Prizes** (exact):

> "The Grand Prize … $2,500 … Winner winner turkey dinner!"
> "Second Place … $1,500 … You are superfly in our books."
> "The Weird Uncle Award … $1,000 … Goes to the strangest agent anyone builds.
> Wouldn't be Thanksgiving without it."

Total pool $5,000. A third-party listing agrees on the split
(<https://hacklist.io/hackathon/3a7a785e-c088-4e6b-ac63-9dc9cd4da1b0>), which
is corroboration, not a primary source.

**Submission** (exact):

> "Post your agent on X, Bluesky, LinkedIn, or Reddit with a short demo, and tag
> us @flydotio. (Video demos always earn "bonus points," but won't actually
> affect your score.)"

> "Send us a link to your code and your demo, along with a sentence or two about
> what your agent does, before midnight PST on Sunday, November 29."

Form: <https://docs.google.com/forms/d/e/1FAIpQLSfZ_xearoDOSRXI3VjAbM4BJlObUdxSFO0SDwyZ8G6M2lapRQ/viewform>

**Rules list** (verbatim bullets):

> - "Hacksgiving runs from Monday, November 23 through Sunday, November 29.
>   Submissions close before midnight PST on November 29."
> - "Your project must be built during Hacksgiving week."
> - "Your project must be an agent that runs on Fly.io Sprites using at least
>   one connector."
> - "You need a Fly.io account to enter. Create it yourself or ask a coding
>   agent to do it for you."
> - "Use any AI tools you like to help you build."
> - "Each submission needs a link to your code, a demo, and a short description
>   of what your agent does."
> - "Developers everywhere are welcome to submit 1 entry."
> - "Projects have to follow the Fly.io terms of service."
> - "Our judges will pick the winners of all three prizes, and we will announce
>   them on Tuesday, December 1st 2026."

**Judging criteria: not found.** The page names six judges (Daniel Gafni /
TypeSafe AI, Carter Rabasa / Box, Scott Johnston / Fly.io, Asaf Ashirov /
Pinecone, Michael Chiang / Ollama, Robert-George Crupa / Apify) and says only
"Our judges will pick the winners." There is **no published rubric, weighting,
or scoring scale**. I searched for one specifically; nothing exists.

**So what:** scoring is a black box decided by six people, four of whom work
for connector partners (Box, Pinecone, Ollama, Apify) and one for the host.
The only legible signals are (a) it must run on a Sprite, (b) it must use a
connector, (c) it should be a *personal* agent, (d) "strangest" is an explicit,
separately funded prize. Anything else we optimise for is a guess — including
"does it work well", which appears nowhere on the page.

---

## 2. Which entries are already public

**How I searched (so the count is honest):**

1. GitHub repository search `hacksgiving sprites` → **40 of `totalCount` 76**
   results returned (API reported `partialReason: max_items`). The 76 includes
   old non-Fly "Hacksgiving" repos (T-Mobile 2018, Yammer 2013, etc.), so 76 is
   not the entry count.
2. GitHub repository search `hacksgiving` (mixed years) → surfaced 3 further
   2026 repos.
3. X/Twitter search `hacksgiving fly.io sprites` → 7 posts, 6 of them entries.
4. `community.fly.io/search.json?q=hacksgiving` → 7 topics, 5 entries.
5. One web search for a gallery/exhibition page → 3 further repos.

**Total distinct named entries found: 50.** That is a floor, from four
partial sources; there is no official public list, and 36 repo results were
never returned to me. Confidence in "50 exist": **high**; confidence in "50 is
all": **none** — expect more.

### Entries (name — one-line pitch — source)

| # | Entry | Pitch (as the author describes it) | Source |
|---|---|---|---|
| 1 | **Canary** | Zero-trust detonation agent: runs any repo/MCP server/CLI in a throwaway Sprite, catches postinstall credential theft and README prompt injection, then wipes with checkpoint restore. | [repo](https://github.com/newtorob/canary-hacksgiving), [post](https://twitter.com/strakedev/status/2126498331446636939) |
| 2 | **Doris** | An AI grandma who plays along with scammers, clicks their links in a throwaway computer, and keeps the evidence. | [repo](https://github.com/tomcode1000/doris) |
| 3 | **Uncle Vern** | 78-year-old retiree who answers scam email and writes back to the scammer, slowly; a ferret has hidden the chequebook. | [topic 29193](https://community.fly.io/t/uncle-vern-a-scambaiter-that-sleeps-on-a-sprite-until-a-scammer-writes-back-hacksgiving/29193) |
| 4 | **prae (praegustator)** | "A computer that gets robbed so you don't." | [repo](https://github.com/hackid02/prae) |
| 5 | **Cupbearer** | Two-Sprite personal poison-taster. | [repo](https://github.com/akorite/hacksgiving-2026) |
| 6 | **Hearth** | Personal agent on one Sprite wired entirely through Sprites connectors (Box + Pinecone). | [topic 29175](https://community.fly.io/t/hearth-a-personal-agent-on-one-sprite-wired-up-entirely-through-sprites-connectors-hacksgiving/29175) |
| 7 | **Cryo** | Keeps agents alive across Sprite restarts using CRIU to freeze memory pages to disk. | [topic 29179](https://community.fly.io/t/freezing-running-agents-on-sprites-with-criu-7-things-the-docs-dont-mention/29179) |
| 8 | **ASHES** | Agent that dies, gets its computer wiped, and leaves one sentence on its own grave for the next life to read. | [post](https://twitter.com/0xileri/status/2126341527215693874) |
| 9 | **Carbon Bouncer** | Eco-gatekeeper that bounces trivial prompts off cloud GPUs and tracks Wh saved. | [post](https://twitter.com/Renerz_iq/status/2126477214975984071) |
| 10 | **SiteDoctor** | Zero-API-key website auditor; calls connectors through the gateway and proves no secrets on disk. | [repo](https://github.com/DevTomilola/sitedoctor), [post](https://twitter.com/Tybez01/status/2126384070825263306) |
| 11 | **Swap-O-Matic** | Photo in, two- and three-way regift swaps out. | [repo](https://github.com/charlesemarsh/swap-o-matic) |
| 12 | **ChessQL** | Stores notes as chess games on Lichess; ~4 bits per move, encrypted with a vault key. | [topic 29194](https://community.fly.io/t/chessql-a-database-where-every-row-is-a-chess-game-hacksgiving/29194) |
| 13 | **LEDGER** | "The agent that keeps receipts on you." | [repo](https://github.com/hdr2804/ledger-hacksgiving) |
| 14 | **Rent Due** | An agent that pays rent to stay alive. | [repo](https://github.com/ahammed-rashad/rent-due) |
| 15 | **Gravy** | Agent that pays its own rent, with a live earn/spend ledger. | [repo](https://github.com/pyfile-toolkit/gravy) |
| 16 | **Darwin** | Self-evolving spatial personal OS. | [repo](https://github.com/connex123/darwin-os) |
| 17 | **Do-over** | Lives three futures and keeps the best one. | [repo](https://github.com/swarmdeepsea/do-over) |
| 18 | **RIS** | One task in, a measured system out — proves gains on held-out cases. | [repo](https://github.com/awa-omg/ris-hacksgiving) |
| 19 | **Seagulled / "Talk to Todd"** | Hires a team of fresh Sprites, checks what they bring back, fires everyone. | [repo](https://github.com/flujo-app/seagulled-sprites) |
| 20 | **Family Three** | "Apps you raise, not prompt" — three apps per request, breed and adopt them. | [repo](https://github.com/exbald/family-three) |
| 21 | **Past You** | Finds past decisions and replays a regression before you change code. | [repo](https://github.com/newtorob/past-you-hacksgiving) |
| 22 | **RENAT** | Revives broken repos in isolated Sprites with checkpoint rollback and independent verification. | [repo](https://github.com/banks02/renat) |
| 23 | **hacksgiving-scout** | Morning scout of hackathons/grants a solo dev in Perth can actually win. | [repo](https://github.com/tomcandev/hacksgiving-scout) |
| 24 | **Scout (fengxiao688)** | Personal research agent. | [repo](https://github.com/fengxiao688/scout) |
| 25 | **Scout (kingfathur)** | Briefs on giveaways, bug bounties, hackathons. | [repo](https://github.com/kingfathur/scout-hacksgiving) |
| 26 | **BountyScout** | Watches for new bug-bounty programs (Apify + Pinecone). | [repo](https://github.com/h05meigames2/bountyscout-hacksgiving) |
| 27 | **FREEDAY Scout** | Job-scout agent. | [repo](https://github.com/GalleylaCryptoCurrancy/freeday-scout) |
| 28 | **Dawn Patrol** | Daily opportunity briefing that never repeats itself (Pinecone memory). | [repo](https://github.com/lampardkarunia/dawn-patrol) |
| 29 | **Morning Numbers** | Market numbers brief. | [repo](https://github.com/itashiki124/morning-numbers) |
| 30 | **Alba** | Morning briefing agent. | [repo](https://github.com/giulianogramaglia69-boop/Alba) |
| 31 | **Ember Briefing** | Morning briefing watching make.fun coding bounties. | [repo](https://github.com/nguyenhuong74/hacksgiving-ember-briefing) |
| 32 | **Tech Digest** | Daily zh-TW tech-news digest via Ollama connector. | [repo](https://github.com/doggy8088/hacksgiving-tech-digest) |
| 33 | **Brief Agent** | Briefs your GitHub activity in plain English (GitHub + OpenRouter). | [repo](https://github.com/Apihpih96/hacksgiving-brief-agent) |
| 34 | **Night Shift** | Reproduces one arXiv paper's core claim every night. | [repo](https://github.com/aladewealth/night-shift) |
| 35 | **Log Detective** | Natural-language log investigation (Pinecone + Ollama). | [repo](https://github.com/sysilion/log-detective) |
| 36 | **DCT Agent** | Read-only Web3 watchdog. | [repo](https://github.com/dct29827/dct-agent) |
| 37 | **upscore** | Personal credit coach. | [repo](https://github.com/MallankG/upscore) |
| 38 | **Personal Sysadmin** | Read-only Linux service triage. | [repo](https://github.com/Seranov67/personal-sysadmin-agent) |
| 39 | **Alfred** | Personal agent that does useful work under policy. | [repo](https://github.com/Daveboycyber/Alfred) |
| 40 | **Sales Sparring Trainer** | Voice sales sparring partner (roleplay drill with a score). | [repo](https://github.com/jorgeivz/sales-sparring-trainer) |
| 41 | **Turkey Negotiator** | Negotiates Thanksgiving leftovers via OpenRouter. | [repo](https://github.com/Baekdegil/turkey-negotiator) |
| 42 | **Supreme Court of Thanks Justice** | An 11-year-old's AI lawyer vs. a family court. | [repo](https://github.com/mconatser/supreme-court-of-thanks-justice) |
| 43 | **Bounty Uncle** | Rambling Thanksgiving uncle who judges open GitHub bounty issues. | [repo](https://github.com/Jarvis-184/bounty-uncle) |
| 44 | **Uncle Odds** | Weird-uncle agent that argues with live Kalshi prices. | [repo](https://github.com/mtulp/uncle-odds) |
| 45 | **Mbah Sawah** | Grumpy farmer uncle diagnosing crops in Indonesian, remembering each plot. | [repo](https://github.com/soshixos/mbah-sawah) |
| 46 | **Chit** | Phone-controlled coding agent. | [repo](https://github.com/coderhema/chit) |
| 47 | **Hive** | Trip-planning agent with a "Plan Doctor" revision loop. | [repo](https://github.com/veerefines/hive-sprite) |
| 48 | **Commit Issues** | Demo agent for a commit-issues product. | [repo](https://github.com/friendly-neighborhood-coding-man/commit-issues-demo) |
| 49 | **X95P7/hacksgiving2026** | No description given. | [repo](https://github.com/X95P7/hacksgiving2026) |
| 50 | **FireSquid6/hacksgiving-2026** | No description given. | [repo](https://github.com/FireSquid6/hacksgiving-2026) |

**So what:** the "agent that gets scammed/hacked so you don't" idea is already
taken **five times over** (Canary, Doris, Uncle Vern, prae, Cupbearer). Every
one of those is *the agent absorbing the attack*, not *the human being drilled*.
That distinction is the only part of Con Artist's premise that is still open —
and it is only open by a hair, because Uncle Vern and Doris are both
scam-adjacent theatre with a strong "weird uncle" hook.

---

## 3. Connector / primitive usage, and where the field clusters

Read from the entries above, not from the catalog (catalog not fetched).
Confidence: **medium-high** for named connectors (self-reported in repo
descriptions and posts); **low** for the exact API surface each one used.

**Named connectors seen:** Pinecone (Hearth, Log Detective, BountyScout, Dawn
Patrol), Box (Hearth), Ollama (Tech Digest, Carbon Bouncer, ASHES), OpenRouter
(Brief Agent, Turkey Negotiator, Hive, Gravy, Scout-kingfathur), GitHub (Brief
Agent, Gravy), Apify (BountyScout). "Gateway" is named explicitly by SiteDoctor
("[calls] Sprites connectors via gateway").

**Non-connector primitives that are doing the real work:**
checkpoint restore / wipe (Canary), CRIU memory snapshot (Cryo), multi-Sprite
fleets (Canary, Seagulled, Cupbearer), policy enforcement (Alfred, RIS).

**Clusters, densest first:**

1. **Morning briefing / digest / scout — ~11 entries** (23, 24, 25, 26, 27, 28,
   29, 30, 31, 32, 33). This is the default idea. Pinecone memory is the
   standard differentiator here ("never repeats itself").
2. **Detonation / poison-taster / scambaiter — 5 entries** (1, 2, 3, 4, 5).
3. **Self-improving / evolutionary OS — 4** (16, 17, 18, 20), plus 19.
4. **Agent infrastructure / reliability — 4** (7, 21, 22, 6).
5. **"My agent earns money" — 2** (14, 15).
6. **Weird-uncle comedy — 4** (43, 44, 45, 42) — explicitly aimed at the
   $1,000 Weird Uncle Award.

**So what:** we are not entering an empty field, and we are not even entering
an empty *sub*-field. We are entering the second-densest cluster with a
different target (the human, not the agent). Connector choice is nearly free —
Pinecone is the crowd favourite, Box is nearly unused, and nobody appears to
use a connector for the *grading* step. Our deterministic grader is
connector-free by design, which is fine for the rules ("at least one"
connector) but means the connector must carry real weight somewhere else.

---

## 4. What judges and the community react to

Confidence: **medium**. This is inference from one week of public numbers, with
a tiny sample and no access to the judges.

Measured engagement on X (from `/v1/scrape/twitter/search`):

| Post | Likes | Reposts | Replies | Views |
|---|---|---|---|---|
| ASHES (@0xileri) | **121** | 13 | 22 | **7,331** |
| Canary (@strakedev) | 2 | 0 | 1 | 142 |
| Carbon Bouncer (@Renerz_iq) | 0 | 0 | 0 | 48 |
| SiteDoctor (@Tybez01) | 0 | 0 | 0 | 22 |
| Pinecone's own promo post | 6 | 3 | 0 | 905 |

ASHES is ~50× the median entry. What it has that the others do not:

1. **A one-sentence story with stakes and a twist** — "My agent can d\*e. for
   real… the only thing that survives is one sentence it leaves on its own
   grave." Not a feature list.
2. **A concrete, verifiable mechanic** bound to the platform's own primitive
   (wipe-on-death), so the story *is* the Sprites pitch.
3. **A demo link**, and an author with 10,967 followers vs 28–389 for the
   zero-engagement posts. Reach is doing a lot of the work; do not over-credit
   the copy.

Conversely, the zero-engagement posts are all "Built X for @flydotio
Hacksgiving — [adjective] agent on a Sprite with zero API keys on disk. Audits
live sites, calls connectors via gateway." That is a spec sheet. The
second-best-performing framing in the whole set is the *weird uncle* persona
(Uncle Vern, Bounty Uncle, Uncle Odds, Mbah Sawah) — four independent entrants
converged on "a character with a voice" as the cheap way to be memorable.

Forum topics had 0 likes each and 1 post each; the forum is a publishing
surface, not a discussion surface. The only real discussion threads are
connector feature requests (topics 29168, 29170: "Box connector: enable file
upload…", "Pinecone connector: allow creating indexes?" — 5 posts each), which
means **the community's actual conversation is about connector gaps**, and a
connector-limitation story gets replies.

**So what:** the visible entries were made visible by a narrative hook plus
demo plus audience, in that order of leverage for us. Feature completeness did
not correlate with attention at all. The Weird Uncle Award is being contested
by at least four people with fully-formed characters, so "funny" alone is not
a lane.

---

## 5. Existing products: scam / phishing training for families

Confidence: **medium**. These were found via one web search
(`consumer phishing simulation product families scam awareness training
service`); I read titles and snippets, **not** the products' own pages or
pricing. Treat the descriptions as vendor claims.

| Product | What it claims to do | Weakness visible from the snippet |
|---|---|---|
| **HomePhish** (<https://app.homephish.com/>) | "AI-powered phishing simulations that teach everyone in your household to recognize and prevent online scams—automatically." | Positions squarely on the exact idea; "AI-powered" is the only stated differentiator. |
| **ScamDrill** (<https://scamdrill.com/>) | "Like a fire drill, but for scams" — simulations for teens, grandparents, or whole orgs. | Org-and-family dual positioning; drills are pre-built, not generated per miss. |
| **LanternPhish** (<https://lanternphish.com/about/>) | "The only family-friendly phishing simulation app available on both iOS and Android", age-appropriate by design. | Mobile-app form factor; content library model. |
| **PhantomClick** (<https://phantomclick.com/>) | "Real phishing simulations. No app downloads." SMS/email/voice; points for ignoring traps. | Gamified scoring, not diagnostic grading. |
| **PhoolPhisher** (<https://phoolphisher.com/>) | Free: send a fake phish to friends, get notified when they click, they get taught. | Friend-to-friend, click-detection only — no response quality. |
| **PhishTested** (<https://phishtested.com/>) | Interactive phishing *quiz* for families, teens, seniors. | Quiz, not a live drill. |

Enterprise-side baseline (well known, not verified this run): KnowBe4,
Proofpoint, Cofense run the same simulation-plus-training loop for employees —
**not confirmed by a primary source in this session**, so do not cite.

**Assessment.** The consumer family segment is real and already has at least
six small players, two of which describe themselves as AI-driven. None of the
snippets describe (a) deterministic grading of *what the person actually
replied*, or (b) automatic generation of a follow-up drill targeted at the
specific mistake. Those are the two things Con Artist claims. So the honest
read: **the category is not novel; the mechanism might be, but is unverified
and easy to copy.** No evidence of an agent-based (as opposed to
template-based) family product was found — but absence of evidence here is
weak, since I read six snippets, not six products.

---

## 6. Published statistics

Confidence noted per figure. I could only verify three of the five sources
requested; UK Action Fraud and Europol are **not found** in this run.

**FBI IC3, 2025 annual report** — <https://www.ic3.gov/annualreport/reports/2025_IC3Report.pdf>
and the FBI press release <https://www.fbi.gov/news/press-releases/cryptocurrency-and-ai-scams-bilk-americans-of-billions> (6 Apr 2026):

- **$20.877 billion** reported losses in 2025, **1,008,597 complaints**,
  **+26%** vs 2024. Confidence: **high** (press release + report PDF, plus
  independent press corroboration).
- "Cyber-enabled fraud accounted for about **85%** of reported losses."
  Confidence: **medium** — this phrasing comes from secondary coverage
  (<https://securitypointbreak.com/2026/04/10/fraud-not-hacking-drove-2025-cyber-losses-fbi-crime-report/>),
  not from a sentence I read in the PDF itself.

**FTC Consumer Sentinel, 2025** — testimony PDF:
<https://search.ftc.gov/system/files/ftc_gov/pdf/ftc-testimony-jec-hearing-on-the-rising-scam-economy.pdf>
(25 Mar 2026):

- **3 million** fraud reports and **$15.9 billion** in reported losses in 2025,
  up from **2.6 million** reports and **$12 billion** in 2024 (figure attributed
  to Lois Greisman, FTC, as quoted by
  <https://www.pymnts.com/cybersecurity/fraud-prevention/2026/consumer-fraud-losses-quintupled-since-2020-ftc-says/>).
  Confidence: **medium-high** for 2025 ($15.9B is repeated across three
  independent outlets); **low** for the exact 2024 baseline — one outlet says
  **$12.5 billion**, another says **$12 billion**. Use "about $12–12.5B in
  2024" or re-check the PDF before publishing a single number.
- Headline "losses quintupled since 2020" is an outlet's framing, not an FTC
  sentence I verified.

**Effectiveness of phishing-simulation training** — this is the part that
matters most, and the primary literature is *negative*:

- **"Anti-Phishing Training (Still) Does Not Work: A Reproduction of Phishing
  Training Inefficacy Grounded in the NIST Phish Scale"** — <https://arxiv.org/abs/2506.19899>
  (Oct 2025). Abstract states organisations train employees, often for
  compliance, and the reproduction finds training inefficacy. Confidence:
  **medium-high** on the title and thesis; I did not read effect sizes.
- **"Understanding the Efficacy of Phishing Training in Practice"**, IEEE S&P
  2025 — <https://doi.org/10.1109/sp61157.2025.00076>. An **8-month randomized
  controlled experiment** evaluating annual awareness training and embedded
  anti-phishing exercises. Confidence: **medium** — I have the abstract line
  ("empirically evaluates… 8-month randomized controlled experiment") but not
  its numeric result.
- **"Content, Nudges and Incentives…"** — <https://arxiv.org/abs/2409.01378>
  (2024): embedded training is widespread, and the paper questions it.
  Confidence: **medium**.
- Counter-weight: **IEEE Access 2022**, <https://doi.org/10.1109/access.2022.3207272>,
  31,000+ participants, 144 campaigns — finds training interacts with email
  difficulty and click-rate. Confidence: **low** on direction (title only).

**Numbers I deliberately did not use:** any "X% of breaches start with
phishing" figure, any "training reduces clicks by N%" figure, any UK/Europol
total. I did not verify them this run and they are the most commonly recycled
unsourced stats in this space.

**So what:** the loss figures are strong and easy to cite correctly. The
*efficacy* literature is the trap: the best recent work says simulated-phishing
training often does not work, which means a pitch built on "our drills reduce
fraud" is standing on the weakest available evidence. The defensible claim is
narrower and more interesting — "we measure whether *this* person can be
fooled *today*, and we adapt" — measurement, not behaviour change.

---

## What this means for Con Artist

### Three changes the evidence supports

1. **Move the claim from "trains your family" to "measures one specific
   person against one specific scam, today."** The phishing-simulation
   efficacy literature is actively hostile (<https://arxiv.org/abs/2506.19899>,
   <https://doi.org/10.1109/sp61157.2025.00076>), while the deterministic
   grader is the one thing none of the six consumer competitors describe.
   Grade, report, and stop there. Behaviour-change claims invite a judge who
   knows the literature to mark us down.

2. **Make the family member the protagonist, not the agent — and say so in the
   first sentence.** Five entries already do "the agent gets scammed so you
   don't" (Canary, Doris, Uncle Vern, prae, Cupbearer). The differentiator is
   not the detonation; it is that a *human* answers and a *grader* rules on it.
   ASHES' 7,331 views vs 22–142 for spec-sheet posts
   (<https://twitter.com/0xileri/status/2126341527215693874>) says the demo
   should open with the human moment: grandma's reply, then the verdict.

3. **Give the connector real weight in the follow-up-drill loop, and pick an
   uncrowded one.** Pinecone is the crowd default (four entries) and Box is
   nearly untouched (Hearth only). If the follow-up drill is generated from a
   stored history of prior misses, that memory is a genuine Pinecone/Box job —
   which converts a rules checkbox into the actual product mechanism. Also
   worth noting: two of the five busiest forum threads are connector feature
   requests (<https://community.fly.io/t/box-connector-enable-file-upload-and-version-endpoints/29168>),
   so a connector-limitation note in the write-up lands with this audience.

### Three claims we should NOT make

1. **"Phishing simulation training reduces fraud."** The strongest recent
   primary work says it often does not work
   (<https://arxiv.org/abs/2506.19899>; the 8-month RCT at
   <https://doi.org/10.1109/sp61157.2025.00076>). We have no eval of our own.
   Say "we measure susceptibility and adapt", never "we reduce risk".

2. **"Nobody is doing this for families."** False and checkable. HomePhish,
   ScamDrill, LanternPhish, PhantomClick, PhoolPhisher and PhishTested all
   sell family scam/phishing drills today. A judge who googles it in thirty
   seconds finds six. Claim the mechanism (deterministic grading + targeted
   follow-up), never the category.

3. **"$20.9B / $15.9B in scam losses proves the need."** The numbers are real
   (IC3 2025: $20.877B; FTC 2025: $15.9B) but they are *reported* losses from
   *self-selected complaints*, they overlap and double-count each other, and
   they say nothing about whether drills help. Cite them once, as context,
   with the year — do not build the pitch's logic on them. Likewise, avoid
   "$12.5B in 2024" — the sources disagree ($12B vs $12.5B).

### Open questions I could not close (budget)

- The connector catalog at <https://fly.io/sprites/ecosystem/#connectors/meta>
  was never fetched; we do not know the official partner list or free-tier
  limits.
- No judge has stated a rubric. "Weird Uncle" is the only legible non-obvious
  signal, and it is already contested by four entrants.
- Whether any of the six family-drill products is actually agent-based. I read
  snippets only.
- UK Action Fraud, Europol, and effective-size numbers from the phishing
  papers: **not found** in this run.
