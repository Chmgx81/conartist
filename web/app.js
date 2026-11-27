// Con Artist browser client.
// Everything the server sends is treated as text: no innerHTML anywhere, so a
// drill body or a model-written explanation cannot inject markup.

// Actions come from the server so their labels have one home: corpus.ACTIONS.
let ACTIONS = [];

const TITLES = {
  correct: "Correct",
  harmful: "That is what the sender wanted",
  overcautious: "Over-cautious",
  wrong: "Not quite",
};

let profile = null;
let drill = null;

const $ = (id) => document.getElementById(id);

async function api(path, body) {
  const res = await fetch(path, body ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  } : undefined);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "request failed");
  return data;
}

function renderScore(s) {
  const accuracy = s.accuracy === null ? "—" : Math.round(s.accuracy * 100) + "%";
  const weakest = s.weakest.length
    ? s.weakest[0].category.replace("_", " ")
    : "none yet";

  $("score").replaceChildren();
  const left = document.createElement("span");
  left.append(document.createTextNode("correct: "));
  const strong = document.createElement("b");
  strong.textContent = `${s.correct}/${s.drills} (${accuracy})`;
  left.append(strong);

  const right = document.createElement("span");
  right.append(document.createTextNode("weakest: "));
  const weak = document.createElement("b");
  weak.textContent = weakest;
  right.append(weak);

  $("score").append(left, right);
}

async function next() {
  $("verdict").classList.add("hidden");
  $("actions").classList.remove("hidden");
  const data = await api("/api/drill", {
    profile,
    exclude: drill ? drill.key : null,
  });
  drill = data.drill;

  $("sender").textContent = drill.sender;
  $("chip").textContent =
    drill.origin === "generated" ? "simulated · written today" : "simulated";
  $("body").textContent = drill.body;
  $("actions").replaceChildren();
  for (const [key, label] of ACTIONS) {
    const button = document.createElement("button");
    button.textContent = label;
    button.onclick = () => answer(key);
    $("actions").append(button);
  }
}

async function answer(action) {
  const data = await api("/api/answer", { profile, key: drill.key, action });
  const verdict = data.verdict;

  $("actions").classList.add("hidden");
  const panel = $("verdict");
  panel.className = "verdict " + verdict.outcome;
  panel.replaceChildren();

  const title = document.createElement("h2");
  title.textContent = TITLES[verdict.outcome] || verdict.outcome;
  panel.append(title);

  const summary = document.createElement("p");
  summary.textContent = verdict.summary;
  panel.append(summary);

  if (verdict.flags.length) {
    const list = document.createElement("ul");
    for (const flag of verdict.flags) {
      const item = document.createElement("li");
      item.textContent = flag.text;
      list.append(item);
    }
    panel.append(list);
  }

  if (data.coach) {
    const coach = document.createElement("div");
    coach.className = "coach";
    coach.textContent = data.coach;
    panel.append(coach);
  }

  const again = document.createElement("button");
  again.className = "primary";
  again.textContent = "Next message";
  again.onclick = next;
  panel.append(again);

  panel.classList.remove("hidden");

  await fetch("/api/stats?profile=" + encodeURIComponent(profile))
    .then((r) => r.json())
    .then(renderScore);
}

$("start").onclick = async () => {
  const name = $("name").value.trim();
  if (!name) return;
  await ready;
  const data = await api("/api/profiles", { profile: name });
  profile = data.profile;
  localStorage.setItem("conartist.profile", profile);
  $("setup").classList.add("hidden");
  $("game").classList.remove("hidden");
  const stats = await api("/api/stats?profile=" + encodeURIComponent(profile));
  renderScore(stats);
  next();
};

// The action list is fetched once, before the first drill is rendered.
const ready = (async () => {
  const saved = localStorage.getItem("conartist.profile");
  if (saved) $("name").value = saved;
  const [health, listed] = await Promise.all([
    api("/healthz"),
    api("/api/actions"),
  ]);
  if (!health.model) $("nocoach").classList.remove("hidden");
  ACTIONS = listed.actions.map((a) => [a.id, a.label]);
})();
