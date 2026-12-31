// Bare-minimum UI: plain JS, no build step. Talks to the backend through /api (nginx proxy).

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let currentGameId = null;

async function api(path, options = {}) {
  const res = await fetch(`/api${path}`, options);
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try { const body = await res.json(); msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail); } catch {}
    throw new Error(msg);
  }
  return res.status === 204 ? null : res.json();
}
const postJson = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

function showError(err) {
  const el = $("#error");
  el.textContent = err ? err.message : "";
  el.hidden = !err;
}
async function run(fn) { try { showError(null); await fn(); } catch (e) { showError(e); } }

// Party-mode calls wait for Claude (a few seconds): block double clicks and show it's working.
async function busy(fn) {
  $("#busy").hidden = false;
  document.querySelectorAll("#game-view button").forEach((b) => (b.disabled = true));
  try { await fn(); }
  catch (e) { await renderGame().catch(() => {}); throw e; }  // re-enable the right buttons, then show the error
  finally { $("#busy").hidden = true; }
}

// ---- tabs ------------------------------------------------------------------
document.querySelectorAll("nav button").forEach((btn) =>
  btn.addEventListener("click", () => run(() => showTab(btn.dataset.tab))));

async function showTab(tab) {
  document.querySelectorAll("main > section").forEach((s) => (s.hidden = s.id !== tab));
  document.querySelectorAll("nav button").forEach((b) =>
    b.dataset.tab === tab ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  if (tab === "tributes") await loadTributes();
  if (tab === "arenas") await loadArenas();
  if (tab === "new-game") await loadNewGame();
  if (tab === "games") await loadGames();
}

// ---- tributes --------------------------------------------------------------
const STATS = ["strength", "agility", "intelligence", "charisma", "survival", "stealth"];
const statCells = (t) => STATS.map((s) => `<td class="num">${t[s]}</td>`).join("");
const notesList = (notes) => notes?.length ? `<ul class="notes">${notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : "";

async function loadTributes() {
  const tributes = await api("/tributes");
  if (!tributes.length) { $("#tribute-list").innerHTML = `<p class="hint">No tributes yet. Write a bio above to add the first one.</p>`; return; }
  $("#tribute-list").innerHTML = `<table><tr><th></th><th>Name</th><th>Age</th><th>Height</th><th>Bio</th>
    <th>STR</th><th>AGI</th><th>INT</th><th>CHA</th><th>SUR</th><th>STE</th><th>Skills / why</th><th></th></tr>
    ${tributes.map((t) => `<tr>
      <td>${t.photo_url ? `<img class="thumb" src="${esc(t.photo_url)}">` : ""}</td>
      <td>${esc(t.name)}</td><td class="num">${esc(t.age)}</td><td class="num">${esc(t.height_cm)}</td><td class="bio-cell">${esc(t.bio)}</td>
      ${statCells(t)}
      <td>${esc(t.skills.join(", ")) || "no skills"} <span class="hint">read by ${esc(t.profile_source === "llm" ? "Claude" : t.profile_source || "hand")}</span>${notesList(t.profile_notes)}</td>
      <td><button data-regen="${t.id}">Regenerate</button> <button data-delete="${t.id}">Delete</button></td></tr>`).join("")}</table>`;
  document.querySelectorAll("[data-delete]").forEach((b) =>
    b.addEventListener("click", () => run(async () => { await api(`/tributes/${b.dataset.delete}`, { method: "DELETE" }); await loadTributes(); })));
  document.querySelectorAll("[data-regen]").forEach((b) =>
    b.addEventListener("click", () => run(async () => { await api(`/tributes/${b.dataset.regen}/regenerate`, { method: "POST" }); await loadTributes(); })));
}

function tributeBody(form) {
  const body = { name: form.get("name"), bio: form.get("bio") };
  if (form.get("gender")) body.gender = form.get("gender");
  for (const k of ["age", "height_cm"]) if (form.get(k)) body[k] = Number(form.get(k));
  return body;
}

$("#preview-btn").addEventListener("click", () => run(async () => {
  const body = tributeBody(new FormData($("#tribute-form")));
  if (!body.bio) throw new Error("Write a bio first");
  const p = await postJson("/tributes/profile-preview", body);
  $("#preview").innerHTML = `<table><tr>${STATS.map((s) => `<th>${s}</th>`).join("")}<th>skills</th></tr>
    <tr>${statCells(p)}<td>${esc(p.skills.join(", "))}</td></tr></table>${notesList(p.profile_notes)}`;
}));

$("#tribute-form").addEventListener("submit", (e) => {
  e.preventDefault();
  run(async () => {
    const form = new FormData(e.target);
    const tribute = await postJson("/tributes", tributeBody(form));
    const photo = form.get("photo");
    if (photo && photo.size) {
      const fd = new FormData();
      fd.append("file", photo);
      await api(`/tributes/${tribute.id}/photo`, { method: "POST", body: fd });
    }
    e.target.reset();
    $("#preview").innerHTML = "";
    await loadTributes();
  });
});

// ---- arenas ----------------------------------------------------------------
async function loadArenas() {
  const arenas = await api("/arenas");
  $("#arena-list").innerHTML = `<table><tr><th>Name</th><th>Terrain</th><th>Climate</th><th>Water</th><th>Water safety</th>
    <th>Food</th><th>Hazard freq.</th><th>Hazards</th><th>Features</th></tr>
    ${arenas.map((a) => `<tr><td><strong>${esc(a.name)}</strong><span class="hint">${esc(a.description)}</span></td><td>${esc(a.terrain)}</td><td>${esc(a.climate)}</td>
      <td class="num">${a.water_availability}</td><td class="num">${a.water_safety}</td><td class="num">${a.food_availability}</td><td class="num">${a.hazard_frequency}</td>
      <td>${esc(a.hazards.join(", ").replaceAll("_", " "))}</td><td>${esc(a.features.join(", ").replaceAll("_", " "))}</td></tr>`).join("")}</table>`;
}

// ---- new game --------------------------------------------------------------
async function loadNewGame() {
  const [arenas, tributes] = await Promise.all([api("/arenas"), api("/tributes")]);
  $("#arena-select").innerHTML = arenas.map((a) => `<option value="${a.id}">${esc(a.name)}</option>`).join("");
  $("#entry-table").innerHTML = `<tr><th>Enter</th><th>Tribute</th><th class="classic-only">You decide</th><th class="party-only">Sober</th></tr>` +
    tributes.map((t, i) => `<tr><td><input type="checkbox" name="enter" value="${t.id}" ${i < MAX_TRIBUTES ? "checked" : ""}></td>
      <td>${esc(t.name)}</td><td class="classic-only"><input type="checkbox" name="human" value="${t.id}"></td>
      <td class="party-only"><input type="checkbox" name="sober" value="${t.id}" title="Drinks become non-alcoholic"></td></tr>`).join("");
  document.querySelectorAll("#entry-table input[name=enter]").forEach((c) => c.addEventListener("change", updateEntryCount));
  updateEntryCount();
  updateMode();
}

function updateMode() {
  const party = $("#mode-select").value === "party";
  $("#party-settings").hidden = !party;
  $("#seed-label").hidden = party;
  $("#entry-help").textContent = party
    ? "Pick 2–12 players. Everyone is a real player; tick \"sober\" for anyone who isn't drinking."
    : "Pick 2–12 tributes. Tick \"you decide\" for the ones whose choices you'll make; the rest are bots.";
  document.querySelectorAll(".party-only").forEach((el) => (el.hidden = !party));
  document.querySelectorAll(".classic-only").forEach((el) => (el.hidden = party));
}
$("#mode-select").addEventListener("change", updateMode);

const MAX_TRIBUTES = 12;
function updateEntryCount() {
  const boxes = [...document.querySelectorAll("#entry-table input[name=enter]")];
  const n = boxes.filter((c) => c.checked).length;
  boxes.forEach((c) => (c.disabled = !c.checked && n >= MAX_TRIBUTES));  // can't pick a 13th
  $("#entry-count").textContent = `${n}/${MAX_TRIBUTES} selected`;
}

$("#game-form").addEventListener("submit", (e) => {
  e.preventDefault();
  run(async () => {
    const form = new FormData(e.target);
    const humans = new Set(form.getAll("human"));
    const sober = new Set(form.getAll("sober"));
    const mode = form.get("mode");
    const body = {
      name: form.get("name"),
      arena_id: Number(form.get("arena_id")),
      mode,
      tributes: form.getAll("enter").map((id) => ({
        tribute_id: Number(id), controller: humans.has(id) ? "human" : "bot", sober: sober.has(id),
      })),
    };
    if (mode === "party") {
      Object.assign(body, {
        language: form.get("language") || "English",
        target_days: Number(form.get("target_days")),
        max_shots: Number(form.get("max_shots")),
        max_sips: Number(form.get("max_sips")),
        players_are_adults: form.get("players_are_adults") === "on",
      });
    } else if (form.get("seed")) body.seed = Number(form.get("seed"));
    const game = await postJson("/games", body);
    currentGameId = game.id;
    await showTab("games");
  });
});

// ---- games -----------------------------------------------------------------
const seenEvents = {};  // game id -> last event id shown, so sounds only play for what just happened
const initials = (name) => (name || "?").trim().split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase();
const portrait = (p) => `<div class="portrait">${p?.photo_url ? `<img src="${esc(p.photo_url)}" alt="">` : esc(initials(p?.name))}</div>`;
const plural = (k, word) => `${k} ${word}${k === 1 ? "" : "s"}`;

async function loadGames() {
  const games = await api("/games");
  $("#game-list").innerHTML = games.length ? `<ul>${games.map((g) =>
    `<li><a href="#" data-game="${g.id}" ${g.id === currentGameId ? 'aria-current="true"' : ""}>${esc(g.name)} #${g.id}</a>
      <span class="hint">${g.status === "finished" ? "finished" : `day ${g.day}`}${g.mode === "party" ? ", party" : ""}</span></li>`).join("")}</ul>`
    : `<p class="hint">No games yet. Start one from "New game".</p>`;
  document.querySelectorAll("[data-game]").forEach((a) =>
    a.addEventListener("click", (e) => { e.preventDefault(); currentGameId = Number(a.dataset.game); run(loadGames); }));
  if (currentGameId) await renderGame();
}

const KIND_LABEL = { escape: "Fate: escape it or accept it", judge: "The room decides" };

async function renderGame() {
  const [game, events] = await Promise.all([api(`/games/${currentGameId}`), api(`/games/${currentGameId}/events`)]);
  const party = game.mode === "party";
  const byId = Object.fromEntries(game.participants.map((p) => [p.id, p]));
  const alive = game.participants.filter((p) => p.alive);
  $("#game-view").hidden = false;

  $("#game-title").textContent = `${game.name}, ${game.arena.name}`;
  const when = game.turn ? `Day ${game.day}, ${game.phase}.` : "The tributes wait on their plates.";
  const limits = party ? ` Limits: ${plural(game.max_shots, "shot")} and ${plural(game.max_sips, "sip")} each.` : "";
  $("#game-status").textContent = `${party ? "Party mode." : "Classic mode."} ${when} ${alive.length} of ${game.participants.length} alive.${limits}`;
  const btn = $("#advance-btn");
  btn.disabled = game.status !== "in_progress";
  btn.textContent = game.status === "finished" ? "The Games are over" : game.turn ? "Advance to the next phase" : "Begin the Games";

  // cards waiting for an answer
  const urgency = { escape: 0, judge: 1, event: 2 };  // fates first: the doomed player must see theirs
  const pending = [...game.pending_choices].sort((a, b) => (urgency[a.kind] ?? 3) - (urgency[b.kind] ?? 3) || a.id - b.id);
  const cards = pending.map((c) => `<article class="choice ${esc(c.kind)}">
      ${KIND_LABEL[c.kind] ? `<span class="kind">${KIND_LABEL[c.kind]}</span>` : ""}
      <span class="who">${esc(byId[c.participant_id]?.name)}</span>
      <p class="prompt">${esc(c.prompt)}</p>
      <div class="options">${c.options.map((o) =>
        `<button data-choice="${c.id}" data-option="${esc(o.key)}">${esc(o.label)}</button>`).join("")}</div>
    </article>`).join("");
  $("#choices").innerHTML = cards || (game.status === "finished" ? victorPanel(game, party)
    : game.turn ? `<p class="waiting">Everyone has answered. Advance when the room is ready.</p>` : "");
  document.querySelectorAll("[data-choice]").forEach((b) =>
    b.addEventListener("click", () => run(() => busy(async () => {
      await postJson(`/games/${currentGameId}/choices/${b.dataset.choice}`, { option: b.dataset.option });
      await loadGames();
    }))));

  // roster: the living first, then the fallen by placement
  const order = [...game.participants].sort((a, b) => (b.alive - a.alive) || ((a.placement ?? 0) - (b.placement ?? 0)));
  $("#roster").innerHTML = order.map((p) => {
    const victor = p.placement === 1;
    const facts = [];
    if (party) facts.push(p.sober ? "sober" : `${plural(p.shots, "shot")}, ${plural(p.sips, "sip")}`);
    if (p.kills) facts.push(plural(p.kills, "kill"));
    if (!p.alive && p.death_cause) facts.push(p.death_cause);
    else if (p.inventory.length) facts.push(p.inventory.join(", "));
    return `<div class="token ${p.alive ? "" : "dead"} ${victor ? "victor" : ""}">
      ${portrait(p)}
      <div>
        <div class="name"><span>${esc(p.name)}</span><span class="meta">${victor ? "Victor" : p.alive ? `${p.health} HP` : `#${p.placement ?? "?"}`}</span></div>
        <div class="bar"><i style="width:${Math.max(0, p.health)}%" class="${p.health < 35 ? "low" : ""}"></i></div>
        <div class="meta">${esc(facts.join(". "))}</div>
      </div>
    </div>`;
  }).join("");

  // the sky
  const fallen = game.participants.filter((p) => !p.alive).sort((a, b) => (b.placement ?? 0) - (a.placement ?? 0));
  $("#sky").innerHTML = fallen.length
    ? fallen.map((p) => `<figure>${portrait(p)}<figcaption>${esc(p.name)}</figcaption></figure>`).join("")
    : `<p class="empty">No one has fallen yet.</p>`;

  $("#log").innerHTML = events.map((e) => {
    const phase = e.kind === "system" && e.text.match(/^-+\s*(.+?)\s*-+$/);  // "--- Day 2 ---"
    return phase ? `<li class="system phase">${esc(phase[1])}</li>` : `<li class="${esc(e.kind)}">${esc(e.text)}</li>`;
  }).join("");
  announce(game, events, byId);
}

function victorPanel(game, party) {
  const victor = game.participants.find((p) => p.placement === 1);
  const head = victor
    ? `${portrait(victor)}<div><p class="victor-name">${esc(victor.name)}</p>
       <p>Victor of ${esc(game.name)}${victor.kills ? `, with ${plural(victor.kills, "kill")}` : ""}.</p></div>`
    : `<div><p class="victor-name">No victor</p><p>The arena took everyone.</p></div>`;
  if (!party) return `<section class="victor-panel">${head}</section>`;
  const tab = [...game.participants].sort((a, b) => (b.shots * 3 + b.sips) - (a.shots * 3 + a.sips));
  return `<section class="victor-panel">${head}</section>
    <h3>The final tab</h3>
    <table><tr><th>Player</th><th>Shots</th><th>Sips</th><th>Placement</th></tr>
    ${tab.map((p) => `<tr><td>${esc(p.name)}${p.sober ? ' <span class="hint">sober</span>' : ""}</td>
      <td class="num">${p.shots}</td><td class="num">${p.sips}</td><td class="num">${p.placement ?? "?"}</td></tr>`).join("")}</table>`;
}

// Sounds and the cannon moment, only for events that are new since the last render.
function announce(game, events, byId) {
  const last = seenEvents[game.id];
  seenEvents[game.id] = events.length ? events[events.length - 1].id : 0;
  if (last === undefined) return;  // first look at this game: don't replay its history
  const fresh = events.filter((e) => e.id > last);
  if (!fresh.length) return;
  const kinds = new Set(fresh.map((e) => e.kind));
  const deaths = fresh.filter((e) => e.kind === "death").map((e) => byId[e.participant_ids[0]]).filter(Boolean);

  if (kinds.has("system")) Sound.play(game.phase === "night" ? "night" : "gong");
  if (kinds.has("fate") && !deaths.length) Sound.play("fate", 0.15);
  if (kinds.has("escape")) Sound.play("escape", 0.1);
  if (kinds.has("drink")) Sound.play("drink", 0.35);
  if (deaths.length) queueFallen(deaths);
  if (kinds.has("victory")) Sound.play("victory", deaths.length ? deaths.length * 2.8 + 0.4 : 0.3);
}

let fallenQueue = [];
let fallenTimer = null;
function queueFallen(list) {
  const idle = !fallenQueue.length && $("#fallen").hidden;
  fallenQueue.push(...list);
  if (idle) nextFallen();
}
function nextFallen() {
  clearTimeout(fallenTimer);
  const p = fallenQueue.shift();
  const overlay = $("#fallen");
  if (!p) { overlay.hidden = true; return; }
  $("#fallen-portrait").outerHTML = portrait(p).replace('class="portrait"', 'id="fallen-portrait" class="portrait"');
  $("#fallen-name").textContent = p.name;
  $("#fallen-cause").textContent = p.death_cause || "";
  overlay.hidden = false;
  overlay.focus();
  Sound.play("cannon");
  fallenTimer = setTimeout(nextFallen, 2800);
}
$("#fallen").tabIndex = -1;
$("#fallen").addEventListener("click", nextFallen);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("#fallen").hidden) { fallenQueue = []; nextFallen(); }
});

$("#advance-btn").addEventListener("click", () => run(() => busy(async () => {
  await api(`/games/${currentGameId}/advance`, { method: "POST" });
  await loadGames();
})));

// ---- sound toggle ----------------------------------------------------------
function syncSoundButton() {
  const btn = $("#sound-btn");
  btn.setAttribute("aria-pressed", String(!Sound.muted));
  btn.textContent = Sound.muted ? "Sound off" : "Sound on";
}
$("#sound-btn").addEventListener("click", () => { if (!Sound.toggle()) Sound.play("drink"); syncSoundButton(); });
syncSoundButton();

run(() => showTab("tributes"));
