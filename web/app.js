// Con Artist browser client.
//
// Everything the server sends is treated as text. No innerHTML anywhere: a
// drill body, a model-written explanation or a profile name can never become
// markup. All DOM is built with createElement and textContent.

const $ = (id) => document.getElementById(id);

const TITLES = {
  correct: "Correct.",
  harmful: "That is what the sender wanted.",
  overcautious: "That one was genuine.",
  wrong: "Not quite.",
};

const state = {
  profile: null,
  drill: null,
  actions: [],
  labels: {},
  categories: [],
  asking: false,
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
  for (const span of taken) {
    fragment.append(document.createTextNode(text.slice(cursor, span.start)));
    const mark = el("mark", "hit", text.slice(span.start, span.end));
    mark.append(el("sup", "hit-n", span.n));
    fragment.append(mark);
    cursor = span.end;
  }
  fragment.append(document.createTextNode(text.slice(cursor)));
  node.replaceChildren(fragment);
}

function renderPhone(drill, options = {}) {
  $("sender").textContent = drill.sender;
  $("handle").textContent = drill.handle || "";
  $("handle").classList.toggle("hidden", !drill.handle);
  $("avatar").textContent = initials(drill.sender);
  $("channel").textContent = (drill.channel || "sms").toUpperCase();
  renderBody(drill.body, options.groups || []);
  $("msgtime").textContent = timeFor(drill.key);
  $("fwd").classList.toggle("hidden", !forwarded(drill.key));
  $("composerText").textContent = options.composer || "Choose a reply on the right";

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

function tick() {
  const now = new Date();
  $("clock").textContent =
    `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
}

// -------------------------------------------------------------------- asking

function renderActions(drill) {
  const box = $("actions");
  box.replaceChildren();
  state.asking = true;

  shuffled(state.actions, drill.key).forEach((action, index) => {
    const button = el("button", "act");
    button.type = "button";
    button.append(
      el("span", "n", String(index + 1).padStart(2, "0")),
      el("span", null, action.label),
    );
    button.addEventListener("click", () => answer(action.id, button));
    box.append(button);
  });
}

async function next() {
  const previous = state.drill ? state.drill.key : null;
  $("verdict").classList.add("hidden");
  $("ask").classList.remove("hidden");
  $("askEyebrow").textContent = "02 — your move";
  $("question").textContent = "What would you do?";
  $("fine").textContent = "Answer as the person you named. There is no timer.";

  const data = await api("/api/drill", { profile: state.profile, exclude: previous });
  state.drill = data.drill;
  renderPhone(data.drill);
  renderActions(data.drill);
  $("actions").querySelectorAll("button").forEach((b) => { b.disabled = false; });
}

async function answer(action, button) {
  if (!state.asking) return;
  state.asking = false;
  $("actions").querySelectorAll("button").forEach((b) => { b.disabled = true; });
  button.classList.add("chosen");

  const data = await api("/api/answer", {
    profile: state.profile,
    key: state.drill.key,
    action,
  });

  renderPhone(state.drill, {
    composer: `You chose: ${state.labels[action] || action}`,
    groups: groupEvidence(data.verdict.flags || [], state.drill.body),
  });
  renderVerdict(data);
  renderProgress(data.stats);
}

// ------------------------------------------------------------------- verdict

function renderVerdict(data) {
  const verdict = data.verdict;
  const panel = $("verdict");
  panel.className = `verdict ${verdict.outcome}`;
  panel.replaceChildren();

  panel.append(
    el("p", "eyebrow", "03 — verdict"),
    el("h2", "outcome", TITLES[verdict.outcome] || verdict.outcome),
  );

  const line = el("div", "scoreline");
  line.append(
    el("span", "delta", `${verdict.score}`),
    el("span", "of", verdict.score === 1 ? "point earned" : "of 1 point"),
  );
  panel.append(line);
  panel.append(el("p", "summary", verdict.summary));

  const groups = groupEvidence(verdict.flags || [], state.drill.body);
  if (groups.length) {
    panel.append(el("p", "section-label", "Evidence in the message"));
    const list = el("ol", "evidence");
    groups.forEach((group, index) => {
      const item = el("li");
      const body = el("div");
      if (group.quote) {
        const raw = group.flags.some((f) => f.id === "lookalike_domain");
        const quote = el(raw ? "span" : "q", raw ? "mono" : null);
        quote.textContent = group.quote;
        body.append(quote);
      }
      for (const flag of group.flags) body.append(el("p", null, flag.text));
      item.append(el("span", "n", String(index + 1).padStart(2, "0")), body);
      list.append(item);
    });
    panel.append(list);
  }

  if (data.coach) {
    const coach = el("div", "coach");
    coach.append(el("span", "coach-label", "The agent's note"), document.createTextNode(data.coach));
    panel.append(coach);
  }

  const expected = verdict.expected
    .map((id) => state.labels[id] || id)
    .join(", ");
  const safe = el("p", "expected");
  safe.append(document.createTextNode("A safe person would: "));
  safe.append(el("b", null, expected || "nothing yet"));
  panel.append(safe);

  const again = el("button", "next");
  again.type = "button";
  again.append(el("span", null, "Next message"), el("span", "arrow", "→"));
  again.addEventListener("click", next);
  panel.append(again);

  if (data.writing) {
    panel.append(el("p", "writing", "Writing a new drill from this mistake…"));
  }

  panel.classList.remove("hidden");
  $("ask").classList.add("hidden");
}

// ------------------------------------------------------------------ progress

function renderProgress(stats) {
  const box = $("progress");
  box.replaceChildren();

  const accuracy =
    !stats || stats.accuracy === null ? "—" : `${Math.round(stats.accuracy * 100)}%`;
  const empty = !stats || !stats.drills;

  const tally = el("div", "tally");
  const accuracyCell = el("div", "big");
  accuracyCell.append(el("b", null, accuracy), el("span", "unit", "accuracy"));
  const streakCell = el("div", "big");
  streakCell.append(
    el("b", null, `${stats ? stats.streak : 0}`),
    el("span", "unit", "in a row"),
  );
  const harmCell = el("div", "big");
  harmCell.append(
    el("b", null, `${stats ? stats.harmful : 0}`),
    el("span", "unit", "harmful"),
  );
  tally.append(accuracyCell, streakCell, harmCell);
  box.append(tally);

  const mastery = el("div", "mastery");
  mastery.append(
    el(
      "p",
      "section-label",
      empty ? "The curriculum" : "Difficulty this person has reached",
    ),
  );

  for (const category of state.categories) {
    const stat = stats && stats.categories ? stats.categories[category.id] : null;
    const level = (stats && stats.levels && stats.levels[category.id]) || 1;

    const row = el("div", stat || !empty ? "mrow" : "mrow dim");
    row.append(el("span", null, category.label));

    const pips = el("div", "pips");
    for (let step = 1; step <= 3; step += 1) {
      const pip = el("i");
      if (step <= level) pip.className = "on";
      pips.append(pip);
    }
    row.append(pips);
    mastery.append(row);
  }

  box.append(mastery);
}

// --------------------------------------------------------------------- start

async function begin(name) {
  const button = $("start");
  button.disabled = true;
  button.textContent = "Starting…";
  try {
    const data = await api("/api/profiles", { profile: name });
    state.profile = data.profile;
    localStorage.setItem("conartist.profile", state.profile);
    $("setup").classList.add("hidden");
    $("run").classList.remove("hidden");
    const stats = await api("/api/stats?profile=" + encodeURIComponent(state.profile));
    renderProgress(stats);
    await next();
  } catch (error) {
    button.disabled = false;
    button.textContent = "Begin a drill";
    $("fine").textContent = String(error.message || error);
  }
}

$("startForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const name = $("name").value.trim();
  if (name) begin(name);
});

// ----------------------------------------------------------------- bootstrap

(async () => {
  tick();
  setInterval(tick, 30000);

  const saved = localStorage.getItem("conartist.profile");
  if (saved) $("name").value = saved;

  const [meta, sample] = await Promise.all([
    api("/api/meta"),
    api("/api/sample").catch(() => null),
  ]);

  state.actions = meta.actions;
  state.categories = meta.categories;
  for (const action of meta.actions) state.labels[action.id] = action.label;

  $("dot").className = meta.model ? "dot live" : "dot off";
  $("statusText").textContent = meta.model ? "agent live" : "code only";

  if (sample && sample.drill) renderPhone(sample.drill, { composer: "Start to answer" });
})();
