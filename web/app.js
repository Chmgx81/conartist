// Con Artist browser client.
//
// Everything the server sends is treated as text. No innerHTML anywhere: a
// drill body, a model-written explanation or a profile name can never become
// markup. All DOM is built with createElement and textContent.

const $ = (id) => document.getElementById(id);

const TITLES = {
  correct: "Caught it.",
  wrong: "Missed it.",
  harmful: "Fell for it.",
  overcautious: "Too careful.",
};

const state = {
  profile: null,
  ready: null,
  drill: null,
  turn: 0,
  chosen: "",
  actions: [],
  labels: {},
  categories: [],
  asking: false,
  // True while the agent owes this person a message written from their miss.
  pendingWrite: false,
};

// ------------------------------------------------------------------ helpers

async function api(path, body) {
  const res = await fetch(path, body
    ? {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    : undefined);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "request failed");
  return data;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function announce(text) {
  $("announce").textContent = text;
}

// A request can fail on a train, a proxy, a paused Sprite. The screen says so
// in a sentence and offers the same action again; it never goes quiet with a
// dead button, which is the one state this product cannot afford.
function showError(message, retry) {
  const box = $("errorBox");
  box.replaceChildren();
  box.append(el("p", null, message));
  const again = el("button", null, "Try again");
  again.type = "button";
  again.addEventListener("click", () => {
    clearError();
    retry();
  });
  box.append(again);
  box.classList.remove("hidden");
  // Below six answer rows on a phone, the alert would be off screen. Bring it
  // to the person who just tapped.
  reveal("errorBox");
}

function clearError() {
  const box = $("errorBox");
  box.replaceChildren();
  box.classList.add("hidden");
}

function initials(name) {
  const words = name.trim().split(/\s+/).filter((w) => /[a-z]/i.test(w));
  if (!words.length) return "#";
  if (words.length === 1) return words[0].slice(0, 2);
  return words[0][0] + words[words.length - 1][0];
}

// A stable pseudo-time per message, so a drill keeps the same clock while it
// is on screen and two different drills do not look copy-pasted.
function timeFor(key) {
  let hash = 0;
  for (const char of key) hash = (hash * 31 + char.charCodeAt(0)) % 100000;
  const hour = 7 + (hash % 13);
  const minute = (hash * 7) % 60;
  return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
}

function forwarded(key) {
  let hash = 0;
  for (const char of key) hash = (hash * 17 + char.charCodeAt(0)) % 1000;
  return hash % 5 === 0;
}

// Shuffle the six choices per drill, so the safe pair never sits in the same
// place and the layout itself gives nothing away.
function shuffled(items, seed) {
  const out = items.slice();
  let hash = 0;
  for (const char of seed) hash = (hash * 33 + char.charCodeAt(0)) % 100000;
  for (let i = out.length - 1; i > 0; i -= 1) {
    hash = (hash * 1103515245 + 12345) % 2147483648;
    const j = hash % (i + 1);
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

// -------------------------------------------------------------------- phone

// The first address in a message, as a real phone would preview it. Kept
// separate from the evidence highlighting because the preview card shows the
// host on its own line, the way iMessage and WhatsApp do.
function firstLink(text) {
  const withScheme = text.match(/https?:\/\/[^\s]+/i);
  const raw = withScheme ? withScheme[0] : (text.match(/[a-z0-9-]+(?:\.[a-z0-9-]+)+\.[a-z]{2,}\/?\S*/i) || [""])[0];
  if (!raw) return null;

  const clean = raw.replace(/[.,;:)]+$/, "");
  const withoutScheme = clean.replace(/^https?:\/\//i, "");
  const slash = withoutScheme.indexOf("/");
  const host = (slash < 0 ? withoutScheme : withoutScheme.slice(0, slash)).toLowerCase();
  const path = slash < 0 ? "" : withoutScheme.slice(slash);
  if (!host) return null;
  return { host, path };
}

function renderPreview(drill, groups = []) {
  const box = $("preview");
  const link = firstLink(drill.body);
  if (!link) {
    box.classList.add("hidden");
    return;
  }

  $("pvMark").textContent = link.host.slice(0, 1).toUpperCase();
  $("pvHost").textContent = link.host;
  $("pvPath").textContent = link.path || "/";

  // If the answer key calls the address a lookalike, the card says so in the
  // same amber the evidence list uses. One fact, marked in both places.
  const flagged = groups.some((group) =>
    group.flags.some((flag) => flag.id === "lookalike_domain"));
  box.classList.toggle("flagged", flagged);
  box.classList.remove("hidden");
}

// The message is plain text until a verdict arrives. Then each quoted line is
// marked inside the bubble, numbered to match the evidence list. This is the
// whole point of the screen: not "you were wrong", but "this is the sentence".
// One sentence can carry two red flags. Grouping by quote keeps the message
// honest: one mark in the bubble, one number, and every warning that line
// earns listed underneath it.
function groupEvidence(flags, body = "") {
  const groups = [];
  const byQuote = new Map();
  for (const flag of flags) {
    if (flag.quote && byQuote.has(flag.quote)) {
      byQuote.get(flag.quote).flags.push(flag);
      continue;
    }
    const group = { quote: flag.quote || "", flags: [flag] };
    if (flag.quote) byQuote.set(flag.quote, group);
    groups.push(group);
  }

  // Number by where the evidence sits in the message, not by the order the
  // answer key happens to list the flags. The reader is following one text.
  const at = (group) => {
    const index = group.quote ? body.indexOf(group.quote) : -1;
    return index < 0 ? Number.MAX_SAFE_INTEGER : index;
  };
  return groups.sort((a, b) => at(a) - at(b));
}

function renderBody(text, groups = []) {
  const node = $("body");
  if (!groups.length) {
    node.replaceChildren(document.createTextNode(text));
    return;
  }

  const taken = [];
  for (const [index, group] of groups.entries()) {
    if (!group.quote) continue;
    const start = text.indexOf(group.quote);
    if (start < 0) continue;
    const end = start + group.quote.length;
    if (taken.some((span) => start < span.end && end > span.start)) continue;
    taken.push({ start, end, n: String(index + 1).padStart(2, "0") });
  }
  taken.sort((a, b) => a.start - b.start);

  const fragment = document.createDocumentFragment();
  let cursor = 0;
  for (const [order, span] of taken.entries()) {
    fragment.append(document.createTextNode(text.slice(cursor, span.start)));
    const mark = el("mark", "hit", text.slice(span.start, span.end));
    // Staggered, so the eye walks down the message instead of meeting a
    // fully-lit page.
    mark.style.setProperty("--d", `${order * 70}ms`);
    // The number pairs the mark with the evidence list. A screen reader that
    // reads "zero one" inside the sentence adds noise, so it is hidden.
    const number = el("sup", "hit-n", span.n);
    number.setAttribute("aria-hidden", "true");
    mark.append(number);
    fragment.append(mark);
    cursor = span.end;
  }
  fragment.append(document.createTextNode(text.slice(cursor)));
  node.replaceChildren(fragment);
}

// The ordinary messages a thread starts with. They are what make the drill look
// like a real delivery rather than a card, and they are written per family so
// the sender stays in character. Personal threads get something a person would
// actually send, which is also how a family scam opens.
const HISTORY = {
  parcel: [
    "Your parcel NL4810022 was delivered on Monday at 11:04. Thank you.",
    "We will message again when your next parcel is out for delivery.",
  ],
  bank: [
    "Your card ending 4471 was used at Sainsbury's on Saturday.",
    "This is a routine alert. No action is needed.",
  ],
  tech_support: [
    "Your support ticket has been closed.",
    "Nothing further is needed from you.",
  ],
  government: [
    "Your last payment was received.",
    "No further action is needed.",
  ],
  investment: ["Good to see you at the weekend.", "Speak soon."],
  boss: ["Do you have a minute?", "It is about the client deck, nothing urgent."],
  family: ["Is this still your number?", "Lost my contacts when I changed phones."],
  job: ["Thanks for sending your CV over.", "We will be in touch."],
  genuine: ["You can reply STOP to opt out of these alerts."],
};

// Older messages are dimmer than the drill and never interactive, so they can
// only ever be read as history.
function renderHistory(drill) {
  const lines = HISTORY[drill.category] || [];
  const box = $("history");
  box.replaceChildren();
  box.classList.toggle("hidden", !lines.length);
  if (!lines.length) return;

  const mark = el("div", "daymark");
  mark.append(el("span", null, "Yesterday"));
  box.append(mark);
  for (const line of lines) box.append(el("p", "prior", line));
}

function renderPhone(drill, options = {}) {
  $("body").classList.remove("graded");
  $("sender").textContent = drill.sender;
  $("handle").textContent = drill.handle || "";
  $("handle").classList.toggle("hidden", !drill.handle);
  $("avatar").textContent = initials(drill.sender);
  $("channel").textContent = (drill.channel || "sms").toUpperCase();
  renderHistory(drill);
  renderBody(drill.body, options.groups || []);
  renderPreview(drill, options.groups || []);
  $("msgtime").textContent = timeFor(drill.key);
  $("fwd").classList.toggle("hidden", !forwarded(drill.key));

  const why = $("why");
  why.replaceChildren();
  if (drill.reason) {
    why.append(
      el("span", "why-tag", `Written for ${state.profile || "this person"}`),
      el("span", "why-why", drill.reason),
    );
    why.classList.remove("hidden");
  } else {
    why.classList.add("hidden");
  }
}

// A delivered message arrives; it does not simply appear. The class is
// removed and re-added in the same frame so a second drill animates too.
function land() {
  const bubble = $("bubble");
  bubble.classList.remove("enter");
  void bubble.offsetWidth;
  bubble.classList.add("enter");
}

function tick() {
  const now = new Date();
  $("clock").textContent =
    `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
}

// Moves the page just enough to put a node in view, and does nothing when it
// already is. The one thing an answer must never look like is a dead tap.
function reveal(id) {
  const node = $(id);
  if (!node) return;
  const box = node.getBoundingClientRect();
  const view = window.innerHeight || document.documentElement.clientHeight;
  if (box.top >= 0 && box.bottom <= view) return;
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  node.scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
}

// -------------------------------------------------------------------- asking

function renderQuestion() {
  const node = $("question");
  node.replaceChildren();
  if (!state.profile) {
    node.textContent = "What would you do?";
    return;
  }
  node.append(
    document.createTextNode("You are "),
    el("b", null, state.profile),
    document.createTextNode(". What do you do?"),
  );
}

function renderActions(drill) {
  const box = $("actions");
  box.replaceChildren();
  state.asking = true;

  shuffled(state.actions, drill.key).forEach((action, index) => {
    const button = el("button", "act");
    button.type = "button";
    button.dataset.action = action.id;
    // The number keys are a real shortcut, so they are advertised to assistive
    // technology rather than left as an undocumented trick.
    button.setAttribute("aria-keyshortcuts", String(index + 1));
    button.append(
      el("span", "n", String(index + 1)),
      el("span", null, action.label),
    );
    button.addEventListener("click", () => answer(action.id, button));
    box.append(button);
  });
}

async function next() {
  clearError();
  state.turn += 1;
  const previous = state.drill ? state.drill.key : null;
  const button = $("verdict").querySelector(".next");
  const label = button ? button.querySelector("span") : null;
  // A miss promises the next message. Asking the server to wait for the write
  // is what keeps that promise from resolving to an unrelated drill; the
  // button already says it is fetching, so the wait is visible.
  const awaiting = state.pendingWrite;
  state.pendingWrite = false;

  // The old verdict stays on screen while the next message is fetched, with
  // its button held down. A blank page during a round trip reads as a bug.
  if (button) {
    button.disabled = true;
    label.textContent = "Fetching";
  }

  try {
    const data = await api("/api/drill", {
      profile: state.profile,
      exclude: previous,
      await_write: awaiting,
    });
    // The server owns the name it stored and the standing after this drill, so
    // one request settles both. Two round trips to the proxy are not free.
    state.profile = data.profile;
    state.drill = data.drill;
    state.chosen = "";
    $("verdict").classList.add("hidden");
    $("actions").classList.remove("hidden");
    $("question").classList.remove("hidden");
    renderQuestion();
    renderPhone(data.drill);
    renderActions(data.drill);
    renderProgress(data.stats);
    land();
    reveal("bubble");
    announce(
      `New message from ${data.drill.sender}. ${state.actions.length} answers.`,
    );
  } catch (error) {
    // The promise is still owed, so the retry waits for the write too.
    state.pendingWrite = awaiting;
    if (button) {
      button.disabled = false;
      label.textContent = "Next message";
    }
    showError(
      `The next message did not arrive. ${String(error.message || error)}`,
      next,
    );
  }
}

async function answer(action, button) {
  if (!state.asking) return;
  state.asking = false;
  clearError();
  state.chosen = state.labels[action] || action;
  const buttons = $("actions").querySelectorAll("button");
  buttons.forEach((b) => { b.disabled = true; });
  button.classList.add("chosen");

  let data;
  try {
    data = await api("/api/answer", {
      profile: state.profile,
      key: state.drill.key,
      action,
    });
  } catch (error) {
    // The answer was not recorded, so the person is still owed a decision.
    state.asking = true;
    state.chosen = "";
    buttons.forEach((b) => { b.disabled = false; });
    button.classList.remove("chosen");
    showError(
      `That answer did not reach the server. ${String(error.message || error)}`,
      () => answer(action, button),
    );
    return;
  }

  state.pendingWrite = Boolean(data.writing);
  renderPhone(state.drill, {
    groups: groupEvidence(data.verdict.flags || [], state.drill.body),
  });
  $("body").classList.add("graded");
  const turn = state.turn;
  const key = state.drill.key;
  // The chosen row settles before the panel is replaced, so the answer reads
  // as an action that was taken rather than a page that jumped.
  window.setTimeout(() => {
    if (turn !== state.turn) return;
    renderVerdict(data);
    renderProgress(data.stats);
    // On a phone the verdict lands below the fold, and an answer that appears
    // to do nothing is the worst state this screen can be in.
    reveal("verdict");
    loadCoach(turn, key, action, data.verdict);
  }, 140);
}

// The coach is a second request on purpose: the marked message, the evidence
// and the safe answer are all code and must not wait for a language model.
async function loadCoach(turn, key, action, verdict) {
  const slot = $("verdict").querySelector(".coach-slot");
  if (!slot || verdict.outcome === "correct") return;

  const reading = el("p", "writing", "The agent is reading your answer");
  reading.setAttribute("role", "status");
  slot.append(reading);
  let coach = null;
  try {
    const data = await api("/api/coach", {
      profile: state.profile,
      key,
      action,
    });
    coach = data.coach;
  } catch (error) {
    coach = null;
  }
  // A late answer belongs to a drill that is no longer on screen.
  if (turn !== state.turn) return;
  slot.replaceChildren();
  if (!coach) return;

  const box = el("div", "coach");
  box.append(
    el("span", "coach-label", "The agent wrote"),
    document.createTextNode(coach),
  );
  slot.append(box);
}

// Numbers pick an answer. The list is shuffled per drill, so the key maps to
// whatever is on screen at that moment, not to a fixed action.
document.addEventListener("keydown", (event) => {
  if (!state.asking || event.metaKey || event.ctrlKey || event.altKey) return;
  const target = event.target;
  if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA")) return;
  const index = Number(event.key) - 1;
  if (!Number.isInteger(index) || index < 0) return;
  const buttons = $("actions").querySelectorAll("button");
  if (buttons[index]) {
    event.preventDefault();
    buttons[index].click();
  }
});

// ------------------------------------------------------------------- verdict

function renderVerdict(data) {
  const verdict = data.verdict;
  const panel = $("verdict");
  panel.className = `verdict ${verdict.outcome}`;
  panel.replaceChildren();

  const title = TITLES[verdict.outcome] || verdict.outcome;
  panel.append(el("h2", "outcome", title));
  // The rule is the mark a teacher makes. It draws itself once.
  panel.append(el("span", "rule"));

  if (state.chosen) {
    const chosen = el("p", "chosen");
    chosen.append(
      document.createTextNode("You chose "),
      el("b", null, state.chosen),
      document.createTextNode("."),
    );
    panel.append(chosen);
  }

  panel.append(el("p", "summary", verdict.summary));

  const groups = groupEvidence(verdict.flags || [], state.drill.body);
  // A genuine message has nothing to point at. Numbering a "no warning signs"
  // note like evidence would claim a finding that is not there.
  const quiet =
    groups.length === 1 &&
    groups[0].flags.length === 1 &&
    groups[0].flags[0].id === "no_flags";

  if (quiet) {
    panel.append(el("p", "section-label", "What it actually was"));
    panel.append(el("p", "plain", groups[0].flags[0].text));
  } else if (groups.length) {
    panel.append(el("p", "section-label", "What gave it away"));
    const list = el("ol", "evidence");
    groups.forEach((group, index) => {
      const item = el("li");
      item.style.setProperty("--i", String(index));
      const body = el("div");
      if (group.quote) {
        // An identity flag quotes the sender line rather than a sentence, so
        // it is shown as the label the phone displayed, not as something the
        // message said.
        if (group.quote === state.drill.sender) {
          body.append(el("span", "sender-chip", group.quote));
        } else {
          const raw = group.flags.some((f) => f.id === "lookalike_domain");
          const quote = el(raw ? "span" : "q", raw ? "mono" : null);
          quote.textContent = group.quote;
          body.append(quote);
        }
      }
      for (const flag of group.flags) body.append(el("p", null, flag.text));
      item.append(el("span", "n", String(index + 1).padStart(2, "0")), body);
      list.append(item);
    });
    panel.append(list);
  }

  // The explanation arrives after the verdict, in its own request, because
  // the model takes about a second and the grade takes twelve milliseconds.
  panel.append(el("div", "coach-slot"));

  const expected = verdict.expected
    .map((id) => state.labels[id] || id)
    .join(", ");
  const safe = el("div", "safeanswer");
  safe.append(
    el("span", null, "The safe answer"),
    el("b", null, expected || "nothing yet"),
  );
  panel.append(safe);

  const again = el("button", "next");
  again.type = "button";
  again.append(el("span", null, "Next message"), el("span", "arrow", "→"));
  again.addEventListener("click", next);
  panel.append(again);

  if (data.writing) {
    const writing = el("p", "writing", "Writing a new drill from this miss");
    writing.setAttribute("role", "status");
    panel.append(writing);
  }

  panel.classList.remove("hidden");
  $("actions").classList.add("hidden");
  $("question").classList.add("hidden");
  announce(`${title} ${verdict.summary}`);
}

// ------------------------------------------------------------------ progress

function renderProgress(stats) {
  const box = $("progress");
  box.replaceChildren();

  // Before the first answer there is no standing, and "0 of 0 correct" is not
  // a scoreboard, it is a reminder that nothing has happened yet.
  const empty = !stats || !stats.drills;
  box.classList.toggle("hidden", empty);
  if (empty) return;

  const drills = stats ? stats.drills : 0;
  const correct = stats ? stats.correct : 0;
  const harmful = stats ? stats.harmful : 0;
  const streak = stats ? stats.streak : 0;

  // The three numbers a person actually wants after an answer: how many were
  // right, whether anything dangerous was given away, and the current run.
  box.append(el("p", "section-label", "Your standing"));
  const grid = el("div", "stats");
  const tiles = [
    [`${correct}`, `of ${drills} correct`, drills && correct === drills ? "good" : ""],
    [
      `${harmful}`,
      harmful === 1 ? "risky answer" : "risky answers",
      harmful ? "bad" : drills ? "good" : "",
    ],
    [`${streak}`, "in a row", streak ? "good" : ""],
  ];
  for (const [value, label, tone] of tiles) {
    const tile = el("div", tone ? `stat ${tone}` : "stat");
    tile.append(el("b", null, value), el("span", null, label));
    grid.append(tile);
  }
  box.append(grid);

  // Difficulty is the machine's own record, so it stays folded away until
  // someone asks for it. Nine rows of levels is not the task on screen.
  const more = el("details", "families");
  more.append(el("summary", null, "Difficulty by family"));
  for (const category of state.categories) {
    // Genuine messages are the control, not a family: they have no levels,
    // so a difficulty row for them would be three pips that mean nothing.
    if (category.id === "genuine") continue;
    const stat = stats && stats.categories ? stats.categories[category.id] : null;
    const level = (stats && stats.levels && stats.levels[category.id]) || 1;

    const row = el("div", "mrow");
    row.append(el("span", null, category.label));

    const pips = el("div", "pips");
    for (let step = 1; step <= 3; step += 1) {
      const pip = el("i");
      if (step <= level) pip.className = "on";
      pips.append(pip);
    }
    row.append(pips);
    more.append(row);
  }
  box.append(more);
}

// --------------------------------------------------------------------- start

// The six answer labels and the sample drill. Both are needed before a drill
// can be answered, and both are cheap, so they travel together.
function loadMeta() {
  return Promise.all([api("/api/meta"), api("/api/sample").catch(() => null)]);
}

// The answer labels, the categories and the sample drill. Both the first load
// and a retry go through here: a retry that fetched the metadata but dropped
// it left the drill on screen with no buttons under it.
function applyMeta([meta, sample]) {
  state.actions = meta.actions;
  state.categories = meta.categories;
  for (const action of meta.actions) state.labels[action.id] = action.label;

  $("dot").className = meta.model ? "dot live" : "dot off";
  $("statusText").textContent = meta.model ? "Agent ready" : "Code only";
  $("status").title = meta.model
    ? "A Sprites connector is attached, so the agent can write."
    : "No connector attached. Code still grades every answer.";

  if (sample && sample.drill) renderPhone(sample.drill);
}

async function begin(name) {
  const button = $("start");
  button.disabled = true;
  button.textContent = "Starting";
  try {
    // The six answer labels come from the server. A fast typist on a slow
    // link could otherwise start a drill with no buttons under it. A failed
    // first fetch is asked again here, so one bad moment at load cannot make
    // every later click fail on the same rejected promise.
    if (state.ready) {
      try {
        applyMeta(await state.ready);
      } catch {
        state.ready = loadMeta();
        applyMeta(await state.ready);
      }
    }
    state.profile = name;
    $("setup").classList.add("hidden");
    $("caption").classList.add("hidden");
    $("name").removeAttribute("aria-invalid");
    $("run").classList.remove("hidden");
    renderQuestion();
    // One request: the profile is created by the drill that is served for it.
    await next();
    localStorage.setItem("conartist.profile", state.profile);
  } catch (error) {
    $("run").classList.add("hidden");
    $("setup").classList.remove("hidden");
    $("caption").classList.remove("hidden");
    button.disabled = false;
    button.textContent = "Begin";
    const note = $("setupError");
    const message = String(error.message || error);
    // A Sprite that did not answer is not the person's name being wrong, and
    // saying so would send them editing a field that was fine.
    const aboutName = /name/i.test(message);
    note.textContent = aboutName
      ? message
      : "The Sprite did not answer. Try again in a moment.";
    note.classList.remove("hidden");
    if (aboutName) {
      $("name").setAttribute("aria-invalid", "true");
    } else {
      $("name").removeAttribute("aria-invalid");
    }
  }
}

// The field comes back prefilled with the last name. Clicking it selects the
// whole name, so typing replaces it instead of producing "MumMum".
$("name").addEventListener("focus", (event) => event.target.select());

$("startForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const name = $("name").value.trim();
  if (!name) {
    // A button that looks dead is worse than a sentence saying what is wrong.
    const note = $("setupError");
    note.textContent = "Type a name first. Any name works, and it stays here.";
    note.classList.remove("hidden");
    $("name").setAttribute("aria-invalid", "true");
    $("name").focus();
    return;
  }
  begin(name);
});

// ----------------------------------------------------------------- bootstrap

(async () => {
  tick();
  setInterval(tick, 30000);

  const saved = localStorage.getItem("conartist.profile");
  if (saved) $("name").value = saved;

  state.ready = loadMeta();

  try {
    applyMeta(await state.ready);
  } catch {
    // The screen must not sit on "Checking the agent" forever. Begin asks
    // again with a fresh request, so this is a message, not a dead end.
    $("statusText").textContent = "Not connected";
    const note = $("setupError");
    note.textContent = "The Sprite did not answer. Begin will try again.";
    note.classList.remove("hidden");
  }
})();
