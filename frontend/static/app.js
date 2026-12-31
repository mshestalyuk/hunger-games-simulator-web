// Bare-minimum UI: plain JS, no build step. Talks to the backend through /api (nginx proxy).
// Interface texts come from i18n.js; game texts arrive from the server in each game's language.

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const t = (key, vars) => I18N.t(key, vars);
const plural = (n, unit) => I18N.plural(n, unit);
let currentGameId = null;
let currentTab = "tributes";

async function api(path, options = {}) {
  const res = await fetch(`/api${path}`, options);
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try { const body = await res.json(); msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail); }
    catch { if (res.status === 504) msg = t("g.timeout"); }
    throw new Error(I18N.serverError(msg));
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

// Gamemaker calls can take a few seconds: block double clicks and show it's working.
async function busy(fn) {
  const el = $("#busy");
  const started = Date.now();
  const tick = () => {
    const s = Math.round((Date.now() - started) / 1000);
    el.textContent = s < 3 ? t("g.deciding") : s < 25 ? t("g.deciding_s", { s }) : t("g.still", { s });
  };
  tick();
  const timer = setInterval(tick, 1000);
  el.hidden = false;
  document.querySelectorAll("#game-view button").forEach((b) => (b.disabled = true));
  try { await fn(); }
  catch (e) { await renderGame().catch(() => {}); throw e; }  // re-enable the right buttons, then show the error
  finally { clearInterval(timer); el.hidden = true; }
}

// ---- AI providers ----------------------------------------------------------
let aiStatus = null;
async function loadAi() {
  if (!aiStatus) aiStatus = await api("/ai");
  return aiStatus;
}
const reader = (key) => t(`reader.${key === "llm" ? "claude" : key || "hand"}`);

// ---- tabs and language -------------------------------------------------------
document.querySelectorAll("nav button").forEach((btn) =>
  btn.addEventListener("click", () => run(() => showTab(btn.dataset.tab))));

async function showTab(tab) {
  currentTab = tab;
  document.querySelectorAll("main > section").forEach((s) => (s.hidden = s.id !== tab));
  document.querySelectorAll("nav button").forEach((b) =>
    b.dataset.tab === tab ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  if (tab === "tributes") await loadTributes();
  if (tab === "arenas") await loadArenas();
  if (tab === "events") await loadEvents();
  if (tab === "new-game") await loadNewGame();
  if (tab === "games") await loadGames();
}

$("#lang-btn").addEventListener("click", () => run(async () => {
  I18N.set(I18N.lang === "uk" ? "en" : "uk");
  syncSoundButton();
  await showTab(currentTab);  // re-render the dynamic parts in the new language
}));

// ---- tributes --------------------------------------------------------------
const STATS = ["strength", "agility", "intelligence", "charisma", "survival", "stealth"];
const statCells = (x) => STATS.map((s) => `<td class="num">${x[s]}</td>`).join("");
const notesList = (notes) => notes?.length ? `<ul class="notes">${notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : "";
const skillList = (skills) => skills.map((s) => I18N.skill(s)).join(", ");

async function loadTributes() {
  const [tributes, ai] = await Promise.all([api("/tributes"), loadAi()]);
  $("#bio-hint").textContent = ai.profiler === "keywords" ? t("trib.hint_keywords") : t("trib.hint_ai", { reader: reader(ai.profiler) });
  if (!tributes.length) { $("#tribute-list").innerHTML = `<p class="hint">${t("trib.none")}</p>`; return; }
  $("#tribute-list").innerHTML = `<table><tr><th></th><th>${t("th.name")}</th><th>${t("th.age")}</th><th>${t("th.height")}</th>
    <th>${t("th.bio")}</th>${STATS.map((s) => `<th title="${esc(I18N.stat(s))}">${I18N.statShort(s)}</th>`).join("")}
    <th>${t("th.skills_why")}</th><th></th></tr>
    ${tributes.map((x) => `<tr>
      <td>${x.photo_url ? `<img class="thumb" src="${esc(x.photo_url)}">` : ""}</td>
      <td>${esc(x.name)}</td><td class="num">${esc(x.age)}</td><td class="num">${esc(x.height_cm)}</td><td class="bio-cell">${esc(x.bio)}</td>
      ${statCells(x)}
      <td>${esc(skillList(x.skills)) || t("trib.no_skills")} <span class="hint">${t("trib.read_by", { who: reader(x.profile_source) })}</span>${notesList(x.profile_notes)}</td>
      <td><button data-regen="${x.id}">${t("btn.regenerate")}</button> <button data-delete="${x.id}">${t("btn.delete")}</button></td></tr>`).join("")}</table>`;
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
  if (!body.bio) throw new Error(t("trib.bio_first"));
  const p = await postJson("/tributes/profile-preview", body);
  $("#preview").innerHTML = `<table><tr>${STATS.map((s) => `<th>${esc(I18N.stat(s))}</th>`).join("")}<th>${t("th.skills")}</th></tr>
    <tr>${statCells(p)}<td>${esc(skillList(p.skills))}</td></tr></table>${notesList(p.profile_notes)}`;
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
  $("#arena-list").innerHTML = `<table><tr><th>${t("th.arena")}</th><th>${t("th.terrain")}</th><th>${t("th.climate")}</th>
    <th>${t("th.water")}</th><th>${t("th.water_safety")}</th><th>${t("th.food")}</th><th>${t("th.hazard_freq")}</th>
    <th>${t("th.hazards")}</th><th>${t("th.features")}</th></tr>
    ${arenas.map((a) => `<tr><td><strong>${esc(I18N.arenaName(a.name))}</strong><span class="hint">${esc(I18N.arenaDesc(a.name, a.description))}</span></td>
      <td>${esc(I18N.terrain(a.terrain))}</td><td>${esc(I18N.climate(a.climate))}</td>
      <td class="num">${a.water_availability}</td><td class="num">${a.water_safety}</td><td class="num">${a.food_availability}</td><td class="num">${a.hazard_frequency}</td>
      <td>${esc(a.hazards.map((h) => I18N.hazard(h)).join(", "))}</td><td>${esc(a.features.map((f) => I18N.feature(f)).join(", "))}</td></tr>`).join("")}</table>`;
}

// ---- events and party tasks --------------------------------------------------
const TASK_KINDS = ["challenge", "dare", "toast"];
let contentLangTouched = false;

async function loadEvents() {
  if (!contentLangTouched) $("#content-lang").value = I18N.lang;
  const lang = $("#content-lang").value;
  const [tasks, events] = await Promise.all([api(`/content/tasks?lang=${lang}`), api(`/content/events?lang=${lang}`)]);
  $("#task-list").innerHTML = TASK_KINDS.map((kind) => {
    const rows = tasks.filter((x) => x.kind === kind);
    return `<h3>${t(`kinds.${kind}`)} <span class="hint">${t("ev.on_count", { on: rows.filter((x) => x.enabled).length, total: rows.length })}</span></h3>
      <table>${rows.map((x) => `<tr class="${x.enabled ? "" : "off"}">
        <td>${esc(x.text)}${x.needs_opponent ? ` <span class="hint">${t("ev.vs")}</span>` : ""}
          ${kind === "toast" ? `<span class="hint">${t("ev.each", { sips: plural(x.sips, "sip") })}</span>` : ""}
          ${x.custom ? `<span class="hint">${t("ev.yours")}</span>` : ""}</td>
        <td class="row-actions"><label class="check"><input type="checkbox" data-task="${x.id}" ${x.enabled ? "checked" : ""}> ${t("ev.on")}</label>
          ${x.custom ? `<button data-task-delete="${x.id}">${t("btn.delete")}</button>` : ""}</td></tr>`).join("")}</table>`;
  }).join("");
  $("#event-list").innerHTML = `<p class="hint">${t("ev.events_on", { on: events.filter((e) => e.enabled).length, total: events.length })}</p>
    <table><tr><th>${t("th.event")}</th><th>${t("th.when")}</th><th>${t("th.options")}</th><th></th></tr>
    ${events.map((e) => `<tr class="${e.enabled ? "" : "off"}">
      <td><strong>${esc(e.title)}</strong>${e.custom ? ` <span class="hint">${t("ev.yours")}</span>` : ""}<span class="hint">${esc(e.prompt)}</span></td>
      <td>${t(`phase.${e.phase}`)}${e.terrains.length ? `<span class="hint">${esc(e.terrains.map((x) => I18N.terrain(x)).join(", "))}</span>` : ""}
        ${e.other !== "none" ? `<span class="hint">${t(`other.${e.other}`)}</span>` : ""}
        <span class="hint">${t(`danger.${e.deadliness}`)}</span></td>
      <td>${e.options.map((o) => esc(o.label)).join("<br>")}</td>
      <td class="row-actions"><label class="check"><input type="checkbox" data-event="${e.id}" ${e.enabled ? "checked" : ""}> ${t("ev.on")}</label>
        ${e.custom ? `<button data-event-delete="${e.id}">${t("btn.delete")}</button>` : ""}</td></tr>`).join("")}</table>`;

  const patch = (path, enabled) => api(path, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled }) });
  document.querySelectorAll("[data-task]").forEach((c) => c.addEventListener("change", () =>
    run(async () => { await patch(`/content/tasks/${c.dataset.task}`, c.checked); await loadEvents(); })));
  document.querySelectorAll("[data-event]").forEach((c) => c.addEventListener("change", () =>
    run(async () => { await patch(`/content/events/${c.dataset.event}`, c.checked); await loadEvents(); })));
  document.querySelectorAll("[data-task-delete]").forEach((b) => b.addEventListener("click", () =>
    run(async () => { await api(`/content/tasks/${b.dataset.taskDelete}`, { method: "DELETE" }); await loadEvents(); })));
  document.querySelectorAll("[data-event-delete]").forEach((b) => b.addEventListener("click", () =>
    run(async () => { await api(`/content/events/${b.dataset.eventDelete}`, { method: "DELETE" }); await loadEvents(); })));
}

$("#content-lang").addEventListener("change", () => { contentLangTouched = true; run(loadEvents); });

$("#task-form").addEventListener("submit", (e) => {
  e.preventDefault();
  run(async () => {
    const form = new FormData(e.target);
    await postJson("/content/tasks", { lang: $("#content-lang").value, kind: form.get("kind"), text: form.get("text"),
      needs_opponent: form.get("needs_opponent") === "on", sips: Number(form.get("sips") || 1) });
    e.target.reset();
    await loadEvents();
  });
});

// ---- new game --------------------------------------------------------------
const MAX_TRIBUTES = 12;

async function loadNewGame() {
  const [arenas, tributes, ai] = await Promise.all([api("/arenas"), api("/tributes"), loadAi()]);
  const ready = ai.providers.filter((p) => p.configured);
  $("#provider-select").innerHTML = ai.providers.map((p) =>
    `<option value="${p.id}" ${p.configured ? "" : "disabled"}>${esc(p.id === "builtin" ? t("provider.builtin") : p.label)}${p.configured ? "" : t("ng.no_key")}</option>`).join("");
  if (ready.length) $("#provider-select").value = ready[0].id;
  $("#arena-select").innerHTML = arenas.map((a) => `<option value="${a.id}">${esc(I18N.arenaName(a.name))}</option>`).join("");
  $("#locale-select").value = I18N.lang;
  if (!$("#game-name").value || ["The Games", "Ігри"].includes($("#game-name").value)) $("#game-name").value = t("ng.default_name");
  $("#entry-table").innerHTML = `<tr><th>${t("th.enter")}</th><th>${t("th.tribute")}</th>
    <th class="classic-only">${t("th.you_decide")}</th><th class="party-only">${t("th.sober")}</th></tr>` +
    tributes.map((x, i) => `<tr><td><input type="checkbox" name="enter" value="${x.id}" ${i < MAX_TRIBUTES ? "checked" : ""}></td>
      <td>${esc(x.name)}</td><td class="classic-only"><input type="checkbox" name="human" value="${x.id}"></td>
      <td class="party-only"><input type="checkbox" name="sober" value="${x.id}" title="${esc(t("ng.sober_title"))}"></td></tr>`).join("");
  document.querySelectorAll("#entry-table input[name=enter]").forEach((c) => c.addEventListener("change", updateEntryCount));
  updateEntryCount();
  updateMode();
}

function updateMode() {
  const party = $("#mode-select").value === "party";
  $("#party-settings").hidden = !party;
  $("#seed-label").hidden = party;
  $("#entry-help").textContent = party ? t("ng.help_party") : t("ng.help_classic");
  document.querySelectorAll(".party-only").forEach((el) => (el.hidden = !party));
  document.querySelectorAll(".classic-only").forEach((el) => (el.hidden = party));
}
$("#mode-select").addEventListener("change", updateMode);

function updateEntryCount() {
  const boxes = [...document.querySelectorAll("#entry-table input[name=enter]")];
  const n = boxes.filter((c) => c.checked).length;
  boxes.forEach((c) => (c.disabled = !c.checked && n >= MAX_TRIBUTES));  // can't pick a 13th
  $("#entry-count").textContent = t("ng.selected", { n, max: MAX_TRIBUTES });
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
      locale: form.get("locale"),
      tributes: form.getAll("enter").map((id) => ({
        tribute_id: Number(id), controller: humans.has(id) ? "human" : "bot", sober: sober.has(id),
      })),
    };
    if (mode === "party") {
      Object.assign(body, {
        ai_provider: form.get("ai_provider") || undefined,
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

async function loadGames() {
  const games = await api("/games");
  $("#game-list").innerHTML = games.length ? `<ul>${games.map((g) =>
    `<li><a href="#" data-game="${g.id}" ${g.id === currentGameId ? 'aria-current="true"' : ""}>${esc(g.name)} #${g.id}</a>
      <span class="hint">${g.status === "finished" ? t("games.finished") : t("games.day", { n: g.day })}${g.mode === "party" ? t("games.party") : ""}</span></li>`).join("")}</ul>`
    : `<p class="hint">${t("games.none")}</p>`;
  document.querySelectorAll("[data-game]").forEach((a) =>
    a.addEventListener("click", (e) => { e.preventDefault(); currentGameId = Number(a.dataset.game); run(loadGames); }));
  if (currentGameId) await renderGame();
}

async function renderGame() {
  const [game, events] = await Promise.all([api(`/games/${currentGameId}`), api(`/games/${currentGameId}/events`)]);
  const party = game.mode === "party";
  const byId = Object.fromEntries(game.participants.map((p) => [p.id, p]));
  const alive = game.participants.filter((p) => p.alive);
  $("#game-view").hidden = false;

  $("#game-title").textContent = `${game.name}, ${I18N.arenaName(game.arena.name)}`;
  const when = game.turn ? t(game.phase === "night" ? "g.night" : "g.day", { day: game.day }) : t("g.waiting_start");
  const extra = party ? t("g.gamemaker", { name: reader(game.ai_provider) })
    + t("g.limits", { shots: plural(game.max_shots, "shot"), sips: plural(game.max_sips, "sip") }) : "";
  $("#game-status").textContent = `${t(party ? "g.mode_party" : "g.mode_classic")} ${when} ${t("g.alive", { alive: alive.length, total: game.participants.length })}${extra}`;
  const btn = $("#advance-btn");
  btn.disabled = game.status !== "in_progress";
  btn.textContent = game.status === "finished" ? t("g.over") : game.turn ? t("g.advance") : t("g.begin");

  // cards waiting for an answer
  const urgency = { escape: 0, judge: 1, event: 2 };  // fates first: the doomed player must see theirs
  const pending = [...game.pending_choices].sort((a, b) => (urgency[a.kind] ?? 3) - (urgency[b.kind] ?? 3) || a.id - b.id);
  const kindLabel = { escape: t("g.kind_escape"), judge: t("g.kind_judge") };
  const cards = pending.map((c) => `<article class="choice ${esc(c.kind)}">
      ${kindLabel[c.kind] ? `<span class="kind">${kindLabel[c.kind]}</span>` : ""}
      <span class="who">${esc(byId[c.participant_id]?.name)}</span>
      <p class="prompt">${esc(c.prompt)}</p>
      <div class="options">${c.options.map((o) =>
        `<button data-choice="${c.id}" data-option="${esc(o.key)}">${esc(o.label)}</button>`).join("")}</div>
    </article>`).join("");
  $("#choices").innerHTML = cards || (game.status === "finished" ? victorPanel(game, party)
    : game.turn ? `<p class="waiting">${t("g.all_answered")}</p>` : "");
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
    if (party) facts.push(p.sober ? t("g.sober") : `${plural(p.shots, "shot")}, ${plural(p.sips, "sip")}`);
    if (p.kills) facts.push(plural(p.kills, "kill"));
    if (!p.alive && p.death_cause) facts.push(p.death_cause);
    else if (p.inventory.length) facts.push(p.inventory.map((i) => I18N.item(i)).join(", "));
    return `<div class="token ${p.alive ? "" : "dead"} ${victor ? "victor" : ""}">
      ${portrait(p)}
      <div>
        <div class="name"><span>${esc(p.name)}</span><span class="meta">${victor ? t("g.victor") : p.alive ? `${p.health} HP` : `#${p.placement ?? "?"}`}</span></div>
        <div class="bar"><i style="width:${Math.max(0, p.health)}%" class="${p.health < 35 ? "low" : ""}"></i></div>
        <div class="meta">${esc(facts.join(". "))}</div>
      </div>
    </div>`;
  }).join("");

  // the sky
  const fallen = game.participants.filter((p) => !p.alive).sort((a, b) => (b.placement ?? 0) - (a.placement ?? 0));
  $("#sky").innerHTML = fallen.length
    ? fallen.map((p) => `<figure>${portrait(p)}<figcaption>${esc(p.name)}</figcaption></figure>`).join("")
    : `<p class="empty">${t("g.no_fallen")}</p>`;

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
       <p>${esc(t("v.victor_of", { game: game.name }))}${victor.kills ? esc(t("v.with_kills", { kills: plural(victor.kills, "kill") })) : ""}.</p></div>`
    : `<div><p class="victor-name">${t("v.none")}</p><p>${t("v.none_text")}</p></div>`;
  if (!party) return `<section class="victor-panel">${head}</section>`;
  const tab = [...game.participants].sort((a, b) => (b.shots * 3 + b.sips) - (a.shots * 3 + a.sips));
  return `<section class="victor-panel">${head}</section>
    <h3>${t("v.tab")}</h3>
    <table><tr><th>${t("th.player")}</th><th>${t("th.shots")}</th><th>${t("th.sips")}</th><th>${t("th.place")}</th></tr>
    ${tab.map((p) => `<tr><td>${esc(p.name)}${p.sober ? ` <span class="hint">${t("g.sober")}</span>` : ""}</td>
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
  btn.textContent = Sound.muted ? t("sound.off") : t("sound.on");
}
$("#sound-btn").addEventListener("click", () => { if (!Sound.toggle()) Sound.play("drink"); syncSoundButton(); });

I18N.apply();
syncSoundButton();
run(() => showTab("tributes"));
