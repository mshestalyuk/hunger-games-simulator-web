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
  document.querySelectorAll("section").forEach((s) => (s.hidden = s.id !== tab));
  if (tab === "tributes") await loadTributes();
  if (tab === "arenas") await loadArenas();
  if (tab === "new-game") await loadNewGame();
  if (tab === "games") await loadGames();
}

// ---- tributes --------------------------------------------------------------
const STATS = ["strength", "agility", "intelligence", "charisma", "survival", "stealth"];
const statCells = (t) => STATS.map((s) => `<td>${t[s]}</td>`).join("");
const notesList = (notes) => notes?.length ? `<ul class="notes">${notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : "";

async function loadTributes() {
  const tributes = await api("/tributes");
  $("#tribute-list").innerHTML = `<table><tr><th></th><th>Name</th><th>Age</th><th>Height</th><th>Bio</th>
    <th>STR</th><th>AGI</th><th>INT</th><th>CHA</th><th>SUR</th><th>STE</th><th>Skills / why</th><th></th></tr>
    ${tributes.map((t) => `<tr>
      <td>${t.photo_url ? `<img class="thumb" src="${esc(t.photo_url)}">` : ""}</td>
      <td>${esc(t.name)}</td><td>${esc(t.age)}</td><td>${esc(t.height_cm)}</td><td>${esc(t.bio)}</td>
      ${statCells(t)}
      <td>${esc(t.skills.join(", "))} <small>(${esc(t.profile_source || "manual")})</small>${notesList(t.profile_notes)}</td>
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
    ${arenas.map((a) => `<tr><td title="${esc(a.description)}">${esc(a.name)}</td><td>${esc(a.terrain)}</td><td>${esc(a.climate)}</td>
      <td>${a.water_availability}</td><td>${a.water_safety}</td><td>${a.food_availability}</td><td>${a.hazard_frequency}</td>
      <td>${esc(a.hazards.join(", "))}</td><td>${esc(a.features.join(", "))}</td></tr>`).join("")}</table>`;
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
async function loadGames() {
  const games = await api("/games");
  $("#game-list").innerHTML = games.length ? `<ul>${games.map((g) =>
    `<li><a href="#" data-game="${g.id}">#${g.id} ${esc(g.name)}</a> (${esc(g.status)}, day ${g.day})</li>`).join("")}</ul>` : "<p>No games yet.</p>";
  document.querySelectorAll("[data-game]").forEach((a) =>
    a.addEventListener("click", (e) => { e.preventDefault(); currentGameId = Number(a.dataset.game); run(renderGame); }));
  if (currentGameId) await renderGame();
}

async function renderGame() {
  const [game, events] = await Promise.all([api(`/games/${currentGameId}`), api(`/games/${currentGameId}/events`)]);
  $("#game-view").hidden = false;
  $("#game-title").textContent = `#${game.id} ${game.name} (${game.arena.name})`;
  const party = game.mode === "party";
  $("#game-status").textContent = `${party ? "Party mode" : "Classic"} · Status: ${game.status} · ` +
    `${game.turn ? `Day ${game.day}, ${game.phase}` : "not started"}` +
    (party ? ` · limits: ${game.max_shots} shots, ${game.max_sips} sips per player` : ` · seed ${game.seed}`);
  $("#advance-btn").disabled = game.status !== "in_progress";

  const byId = Object.fromEntries(game.participants.map((p) => [p.id, p]));
  const TAGS = { event: "", escape: "Fate: escape or accept", judge: "Group decides" };
  $("#choices").innerHTML = game.pending_choices.map((c) => `<div class="choice ${esc(c.kind)}">
      ${TAGS[c.kind] ? `<div class="tag">${TAGS[c.kind]}</div>` : ""}
      <strong>${esc(byId[c.participant_id]?.name)}</strong>: ${esc(c.prompt)}
      ${c.options.map((o) => `<button data-choice="${c.id}" data-option="${esc(o.key)}">${esc(o.label)}</button>`).join("")}
    </div>`).join("");
  document.querySelectorAll("[data-choice]").forEach((b) =>
    b.addEventListener("click", () => run(() => busy(async () => {
      await postJson(`/games/${currentGameId}/choices/${b.dataset.choice}`, { option: b.dataset.option });
      await loadGames();
    }))));

  const n = (k, word) => `${k} ${word}${k === 1 ? "" : "s"}`;
  const drinkCell = (p) => party ? `<td>${p.sober ? "sober" : `${n(p.shots, "shot")}, ${n(p.sips, "sip")}`}</td>` : "";
  $("#participants").innerHTML = `<tr><th></th><th>Name</th><th>Ctrl</th>${party ? "<th>Drinks</th>" : ""}<th>HP</th><th>Hunger</th><th>Thirst</th>
    <th>Inventory</th><th>Alliance</th><th>Kills</th><th>Place</th><th>Fate</th></tr>` +
    game.participants.map((p) => `<tr class="${p.alive ? "" : "dead"}">
      <td>${p.photo_url ? `<img class="thumb" src="${esc(p.photo_url)}">` : ""}</td>
      <td>${esc(p.name)}</td><td>${esc(p.controller)}</td>${drinkCell(p)}<td>${p.health}</td><td>${p.hunger}</td><td>${p.thirst}</td>
      <td>${esc(p.inventory.join(", "))}</td><td>${esc(p.alliance_id)}</td><td>${p.kills}</td>
      <td>${esc(p.placement)}</td><td>${esc(p.death_cause)}</td></tr>`).join("");

  $("#log").innerHTML = events.map((e) => `<li class="${esc(e.kind)}">${esc(e.text)}</li>`).join("");
}

$("#advance-btn").addEventListener("click", () => run(() => busy(async () => {
  await api(`/games/${currentGameId}/advance`, { method: "POST" });
  await loadGames();
})));

run(() => showTab("tributes"));
