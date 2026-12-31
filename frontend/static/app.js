// Plain JS, no build step. Talks to the backend through /api (nginx proxy).
// Interface texts come from i18n.js; game texts arrive from the server in each game's language.

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const t = (key, vars) => I18N.t(key, vars);
const plural = (n, unit) => I18N.plural(n, unit);
const reduceMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
let currentGameId = null;
let currentTab = "tributes";

async function api(path, options = {}) {
  const res = await fetch(`/api${path}`, options);
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      msg = typeof body.detail === "string" ? body.detail
        : Array.isArray(body.detail) ? body.detail.map((d) => String(d.msg).replace(/^Value error, /, "")).join("; ")
        : JSON.stringify(body.detail);
    } catch {}
    throw Object.assign(new Error(I18N.serverError(msg)), { status: res.status, raw: msg });
  }
  return res.status === 204 ? null : res.json();
}
const sendJson = (method, path, body) =>
  api(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const postJson = (path, body) => sendJson("POST", path, body);

function showError(err) {
  const el = $("#error");
  el.textContent = err ? err.message : "";
  el.hidden = !err;
  if (err) el.scrollIntoView({ block: "nearest", behavior: reduceMotion() ? "auto" : "smooth" });
}
async function run(fn) { try { showError(null); await fn(); } catch (e) { showError(e); } }

// Block double clicks while the server works; on an error, re-render so the right buttons come back.
let working = false;
async function busy(fn) {
  if (working) return;
  working = true;
  document.querySelectorAll("#game-view button").forEach((b) => (b.disabled = true));
  try { await fn(); }
  catch (e) { await renderGame().catch(() => {}); throw e; }
  finally { working = false; }
}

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
  if (tab === "events") await loadContent();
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
  $("#clear-tributes").hidden = !tributes.length;
  if (!tributes.length) { $("#tribute-list").innerHTML = `<p class="hint">${t("trib.none")}</p>`; return; }
  $("#tribute-list").innerHTML = `<table><tr><th></th><th>${t("th.name")}</th><th>${t("th.age")}</th><th>${t("th.height")}</th>
    <th>${t("th.bio")}</th>${STATS.map((s) => `<th title="${esc(I18N.stat(s))}">${I18N.statShort(s)}</th>`).join("")}
    <th>${t("th.skills_why")}</th><th></th></tr>
    ${tributes.map((x) => `<tr>
      <td>${x.photo_url ? `<img class="thumb" src="${esc(x.photo_url)}">` : ""}</td>
      <td>${esc(x.name)}</td><td class="num">${esc(x.age)}</td><td class="num">${esc(x.height_cm)}</td><td class="bio-cell">${esc(x.bio)}</td>
      ${statCells(x)}
      <td>${esc(skillList(x.skills)) || t("trib.no_skills")} <span class="hint">${t("trib.read_by", { who: reader(x.profile_source) })}</span>${notesList(x.profile_notes)}</td>
      <td class="row-buttons"><button data-edit="${x.id}">${t("btn.edit")}</button> <button data-regen="${x.id}">${t("btn.regenerate")}</button> <button data-delete="${x.id}">${t("btn.delete")}</button></td></tr>`).join("")}</table>`;
  document.querySelectorAll("[data-edit]").forEach((b) =>
    b.addEventListener("click", () => editTribute(b.closest("tr"), tributes.find((x) => String(x.id) === b.dataset.edit))));
  document.querySelectorAll("[data-delete]").forEach((b) =>
    b.addEventListener("click", () => run(async () => {
      const id = b.dataset.delete;
      try { await api(`/tributes/${id}`, { method: "DELETE" }); }
      catch (e) {
        if (e.status !== 409) throw e;
        const games = Number(e.raw.match(/in (\d+) game/)?.[1] || 1);
        const name = tributes.find((x) => String(x.id) === id)?.name;
        if (!confirm(t("trib.confirm_one", { name, games: plural(games, "gamein") }))) return;
        await api(`/tributes/${id}?with_games=true`, { method: "DELETE" });
      }
      await loadTributes();
    })));
  document.querySelectorAll("[data-regen]").forEach((b) =>
    b.addEventListener("click", () => run(async () => { await api(`/tributes/${b.dataset.regen}/regenerate`, { method: "POST" }); await loadTributes(); })));
}

// Edit a tribute in place. Saving a new bio, age, height or gender regenerates stats and skills.
function editTribute(row, x) {
  if (document.querySelector("#tribute-list tr.editing")) return;  // one at a time
  row.classList.add("editing");
  row.innerHTML = `<td colspan="13"><form class="edit-form form-grid">
    <label><span>${t("f.name")}</span> <input name="name" required maxlength="100" value="${esc(x.name)}"></label>
    <label><span>${t("f.age")}</span> <input name="age" type="number" min="0" max="150" value="${esc(x.age ?? "")}"></label>
    <label><span>${t("f.gender")}</span> <input name="gender" maxlength="20" value="${esc(x.gender ?? "")}"></label>
    <label><span>${t("f.height")}</span> <input name="height_cm" type="number" min="40" max="260" value="${esc(x.height_cm ?? "")}"></label>
    <label class="wide"><span>${t("f.bio")}</span> <span class="hint">${t("trib.edit_hint")}</span>
      <textarea name="bio" rows="4" required maxlength="4000">${esc(x.bio)}</textarea></label>
    <label class="wide"><span>${t("trib.new_photo")}</span> <input name="photo" type="file" accept="image/*"></label>
    <div class="wide actions"><button type="submit" class="primary">${t("btn.save")}</button>
      <button type="button" data-cancel>${t("btn.cancel")}</button></div>
  </form></td>`;
  const form = row.querySelector("form");
  form.querySelector("textarea").focus();
  row.querySelector("[data-cancel]").addEventListener("click", () => run(loadTributes));
  form.addEventListener("keydown", (e) => { if (e.key === "Escape") row.querySelector("[data-cancel]").click(); });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    run(async () => {
      const f = new FormData(form);
      const num = (k) => (f.get(k) ? Number(f.get(k)) : null);
      await sendJson("PATCH", `/tributes/${x.id}`, { name: f.get("name"), bio: f.get("bio"), gender: f.get("gender") || null,
                                                     age: num("age"), height_cm: num("height_cm") });
      const photo = f.get("photo");
      if (photo && photo.size) {
        const fd = new FormData();
        fd.append("file", photo);
        await api(`/tributes/${x.id}/photo`, { method: "POST", body: fd });
      }
      await loadTributes();
    });
  });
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

// Several tributes at once: blocks separated by an empty line. First line "Name, 27, 165"
// (numbers optional: 100+ is the height, anything smaller the age); the lines below are the bio.
function parseBulk(text) {
  return text.split(/\n\s*\n/).map((b) => b.trim()).filter(Boolean).map((block) => {
    const [first, ...rest] = block.split("\n");
    const parts = first.split(/[,;|]/).map((x) => x.trim()).filter(Boolean);
    const tribute = { name: parts[0] || "", bio: rest.join(" ").replace(/\s+/g, " ").trim() };
    for (const part of parts.slice(1)) {
      const n = Number((part.match(/\d+/) || [])[0]);
      if (!n) continue;
      if (n >= 100 && n <= 260) tribute.height_cm = n;
      else if (n < 100 && tribute.age == null) tribute.age = n;
    }
    return tribute;
  });
}

function bulkProblems(list) {
  const missing = list.find((x) => !x.bio);
  return missing ? t("bulk.no_bio", { name: missing.name || "?" }) : "";
}

$("#bulk-form textarea").addEventListener("input", (e) => {
  const list = parseBulk(e.target.value);
  $("#bulk-preview").textContent = !list.length ? ""
    : bulkProblems(list) || t("bulk.preview", { n: list.length, names: list.map((x) => x.name).join(", ") });
});

$("#bulk-form").addEventListener("submit", (e) => {
  e.preventDefault();
  run(async () => {
    const list = parseBulk(new FormData(e.target).get("text"));
    const problem = bulkProblems(list);
    if (problem) throw new Error(problem);
    const added = await postJson("/tributes/bulk", { tributes: list });
    e.target.reset();
    $("#bulk-preview").textContent = t("bulk.added", { n: added.length });
    await loadTributes();
  });
});

$("#clear-tributes").addEventListener("click", () => run(async () => {
  const [tributes, games] = await Promise.all([api("/tributes"), api("/games")]);
  if (!tributes.length) return;
  const n = plural(tributes.length, "tribute");
  const question = games.length ? t("trib.confirm_all_games", { n, games: games.length }) : t("trib.confirm_all", { n });
  if (!confirm(question)) return;
  await api(`/tributes?with_games=${games.length ? "true" : "false"}`, { method: "DELETE" });
  currentGameId = null;
  await loadTributes();
}));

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

// ---- duels, stakes and arena events (the content database) ---------------------
const CATEGORIES = ["physical", "mind", "social", "luck", "drinking", "talent"];
const FORM_TARGETS = ["none", "alive", "all", "random", "tallest", "youngest", "oldest", "lowest_hp", "last_loser"];
const SINGLE_TARGETS = new Set(["random", "lowest_hp", "highest_hp", "most_wins", "last_loser", "last_winner",
  "drunkest", "soberest", "tallest", "shortest", "oldest", "youngest"]);
let contentLangTouched = false;

const drinkText = (sips, shots = 0) => [shots && plural(shots, "shot"), sips && plural(sips, "sip")].filter(Boolean).join(" + ");
// Before a duel nobody knows who wins: show {winner}/{loser} as words, capitalised at the start.
function roleText(text, names = {}) {
  const out = String(text || "")
    .replaceAll("{winner}", names.winner ?? (I18N.lang === "uk" ? "переможець" : "the winner"))
    .replaceAll("{loser}", names.loser ?? (I18N.lang === "uk" ? "програвший" : "the loser"))
    .replaceAll("{a}", names.a ?? "A").replaceAll("{b}", names.b ?? "B")
    .replaceAll("{name}", names.name ?? (I18N.lang === "uk" ? "(ім'я)" : "(name)"));
  return out.charAt(0).toUpperCase() + out.slice(1);
}

function toggleCell(kind, x) {
  return `<td class="row-actions"><label class="check"><input type="checkbox" data-toggle="${kind}" data-id="${x.id}" ${x.enabled ? "checked" : ""}> ${t("c.on")}</label>
    ${x.custom ? `<button data-remove="${kind}" data-id="${x.id}">${t("btn.delete")}</button>` : ""}</td>`;
}
const countLine = (rows) => `<span class="hint">${t("c.on_count", { on: rows.filter((x) => x.enabled).length, total: rows.length })}</span>`;
const mine = (x) => (x.custom ? ` <span class="tag">${t("c.yours")}</span>` : "");
const fromDay = (x) => (x.min_day > 1 ? ` <span class="hint inline">${t("c.from_day", { n: x.min_day })}</span>` : "");

function ruleSummary(r) {
  const parts = [t("sum.loser", { drink: drinkText(r.loser_sips, r.loser_shots) })];
  if (r.winner_sips) parts.push(t("sum.winner", { drink: drinkText(r.winner_sips) }));
  if (r.others_sips) parts.push(t("sum.others", { drink: drinkText(r.others_sips) }));
  if (r.give_sips) parts.push(t("sum.give", { sips: plural(r.give_sips, "sip") }));
  return parts.join("; ");
}

function eventSummary(e) {
  const parts = [t(`target.${e.target}`).replace(/ \(\{name\}.*\)$/, "").replace(" ({name})", "")];
  if (e.sips || e.shots) parts.push(drinkText(e.sips, e.shots));
  if (e.hp) parts.push(t("sum.hp", { hp: e.hp > 0 ? `+${e.hp}` : `−${-e.hp}` }));
  if (e.others_sips) parts.push(t("sum.others", { drink: drinkText(e.others_sips) }));
  return `${t(`phase.${e.phase}`)}. ${parts.join(", ")}`;
}

async function loadContent() {
  if (!contentLangTouched) $("#content-lang").value = I18N.lang;
  const lang = $("#content-lang").value;
  const [games, rules, events] = await Promise.all([
    api(`/content/duel-games?lang=${lang}`), api(`/content/drink-rules?lang=${lang}`), api(`/content/arena-events?lang=${lang}`)]);
  $("#room-category").innerHTML = CATEGORIES.map((c) => `<option value="${c}">${t(`cat.${c}`)}</option>`).join("");
  $("#event-target").innerHTML = FORM_TARGETS.map((x) => `<option value="${x}">${esc(t(`target.${x}`))}</option>`).join("");

  const room = games.filter((g) => g.kind === "room");
  $("#room-list").innerHTML = CATEGORIES.map((cat) => {
    const rows = room.filter((g) => g.category === cat);
    if (!rows.length) return "";
    return `<h4 class="group-head">${t(`cat.${cat}`)} ${countLine(rows)}</h4>
      <table class="content-table">${rows.map((g) => `<tr class="${g.enabled ? "" : "off"}">
        <td><strong>${esc(g.title)}</strong>${mine(g)}${fromDay(g)}<span class="hint">${esc(roleText(g.text))}</span>
          ${g.both_sips ? `<span class="hint">${t("c.both_sips", { drink: plural(g.both_sips, "sip") })}</span>` : ""}</td>
        ${toggleCell("duel-games", g)}</tr>`).join("")}</table>`;
  }).join("");

  const dice = games.filter((g) => g.kind === "dice");
  $("#dice-list").innerHTML = `<p>${countLine(dice)}</p><table class="content-table">${dice.map((g) => `<tr class="${g.enabled ? "" : "off"}">
      <td><strong>${esc(g.title)}</strong>${mine(g)}<span class="hint">${esc(roleText(g.text))}</span></td>
      <td class="meta-cell">${esc(I18N.stat(g.stat))}${g.skills.length ? `<span class="hint">+3: ${esc(g.skills.map((s) => I18N.skill(s)).join(", "))}</span>` : ""}
        ${g.terrains.length ? `<span class="hint">${esc(g.terrains.map((x) => I18N.terrain(x)).join(", "))}</span>` : ""}</td>
      ${toggleCell("duel-games", g)}</tr>`).join("")}</table>`;

  $("#rule-list").innerHTML = `<p>${countLine(rules)}</p><table class="content-table">${rules.map((r) => `<tr class="${r.enabled ? "" : "off"}">
      <td><strong>${esc(r.title)}</strong>${mine(r)}${fromDay(r)}${r.note ? `<span class="hint">${esc(roleText(r.note))}</span>` : ""}</td>
      <td class="meta-cell">${esc(ruleSummary(r))}</td>${toggleCell("drink-rules", r)}</tr>`).join("")}</table>`;

  $("#event-list").innerHTML = `<p>${countLine(events)}</p><table class="content-table">${events.map((e) => `<tr class="${e.enabled ? "" : "off"}">
      <td><strong>${esc(e.title)}</strong>${mine(e)}${fromDay(e)}<span class="hint">${esc(roleText(e.text))}</span></td>
      <td class="meta-cell">${esc(eventSummary(e))}${e.terrains.length ? `<span class="hint">${esc(e.terrains.map((x) => I18N.terrain(x)).join(", "))}</span>` : ""}</td>
      ${toggleCell("arena-events", e)}</tr>`).join("")}</table>`;

  document.querySelectorAll("[data-toggle]").forEach((c) => c.addEventListener("change", () => run(async () => {
    await sendJson("PATCH", `/content/${c.dataset.toggle}/${c.dataset.id}`, { enabled: c.checked });
    c.closest("tr").classList.toggle("off", !c.checked);
  })));
  document.querySelectorAll("[data-remove]").forEach((b) => b.addEventListener("click", () => run(async () => {
    await api(`/content/${b.dataset.remove}/${b.dataset.id}`, { method: "DELETE" });
    await loadContent();
  })));
}

$("#content-lang").addEventListener("change", () => { contentLangTouched = true; run(loadContent); });
const newKey = (prefix) => `${prefix}_${Date.now().toString(36)}`;

$("#room-form").addEventListener("submit", (e) => {
  e.preventDefault();
  run(async () => {
    const f = new FormData(e.target);
    await postJson("/content/duel-games", { key: newKey("my_game"), lang: $("#content-lang").value, kind: "room",
      category: f.get("category"), title: f.get("title"), text: f.get("text"), both_sips: Number(f.get("both_sips") || 0) });
    e.target.reset();
    await loadContent();
  });
});

$("#event-form").addEventListener("submit", (e) => {
  e.preventDefault();
  run(async () => {
    const f = new FormData(e.target);
    const target = f.get("target");
    let text = f.get("text");
    if (SINGLE_TARGETS.has(target) && !text.includes("{name}")) text = `{name}: ${text}`;  // say who it is
    await postJson("/content/arena-events", { key: newKey("my_event"), lang: $("#content-lang").value, title: f.get("title"),
      text, target, sips: target === "none" ? 0 : Number(f.get("sips") || 0) });
    e.target.reset();
    await loadContent();
  });
});

// ---- new game --------------------------------------------------------------
const MAX_TRIBUTES = 12;
const PACE_FACTOR = { short: 2.15, normal: 2.5, long: 2.95 };  // duels per player, from simulated games

async function loadNewGame() {
  const [arenas, tributes] = await Promise.all([api("/arenas"), api("/tributes")]);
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
$("#pace-select").addEventListener("change", updateEntryCount);

function updateEntryCount() {
  const boxes = [...document.querySelectorAll("#entry-table input[name=enter]")];
  const n = boxes.filter((c) => c.checked).length;
  boxes.forEach((c) => (c.disabled = !c.checked && n >= MAX_TRIBUTES));  // can't pick a 13th
  $("#entry-count").textContent = t("ng.selected", { n, max: MAX_TRIBUTES });
  const duels = n <= 2 ? 1 : Math.round(n * PACE_FACTOR[$("#pace-select").value]);
  $("#pace-estimate").textContent = n >= 2 ? t("ng.estimate", { duels: plural(duels, "duel"), n }) : "";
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
        pace: form.get("pace"),
        max_shots: Number(form.get("max_shots")),
        max_sips: Number(form.get("max_sips")),
        players_are_adults: form.get("players_are_adults") === "on",
      });
    } else if (form.get("seed")) body.seed = Number(form.get("seed"));
    const game = await postJson("/games", body);
    currentGameId = game.id;
    await showTab("games");
    if (game.mode === "party") openParade(game);  // meet the tributes first
  });
});

// ---- games -----------------------------------------------------------------
const seenEvents = {};  // game id -> last event id shown, so sounds only play for what just happened
const animated = new Set();  // result stages already animated (dice, HP bars)
let currentGame = null;
const initials = (name) => (name || "?").trim().split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase();
const portrait = (p, extra = "") => `<div class="${`portrait ${extra}`.trim()}">${p?.photo_url ? `<img src="${esc(p.photo_url)}" alt="">` : esc(initials(p?.name))}</div>`;
const record = (game, p) => game.plan?.record?.[p.id] ?? { w: 0, l: 0 };
const recordText = (game, p) => { const r = record(game, p); return `${plural(r.w, "win")}, ${plural(r.l, "loss")}`; };

async function loadGames() {
  const games = await api("/games");
  if (currentGameId && !games.some((g) => g.id === currentGameId)) {  // deleted meanwhile
    currentGameId = null; currentGame = null;
    $("#game-view").hidden = true;
  }
  $("#game-list").innerHTML = games.length ? `<ul>${games.map((g) =>
    `<li><a href="#" data-game="${g.id}" ${g.id === currentGameId ? 'aria-current="true"' : ""}>${esc(g.name)} #${g.id}</a>
      <span class="hint">${g.status === "finished" ? t("games.finished") : t("games.day", { n: g.day })}${g.mode === "party" ? t("games.party") : ""}</span></li>`).join("")}</ul>`
    : `<p class="hint">${t("games.none")}</p>`;
  $("#clear-games").hidden = !games.length;
  document.querySelectorAll("[data-game]").forEach((a) =>
    a.addEventListener("click", (e) => { e.preventDefault(); currentGameId = Number(a.dataset.game); run(loadGames); }));
  if (currentGameId) await renderGame();
}

async function renderGame() {
  const [game, events] = await Promise.all([api(`/games/${currentGameId}`), api(`/games/${currentGameId}/events`)]);
  currentGame = game;
  const party = game.mode === "party";
  const byId = Object.fromEntries(game.participants.map((p) => [p.id, p]));
  const alive = game.participants.filter((p) => p.alive);
  $("#game-view").hidden = false;

  $("#game-title").textContent = `${game.name}, ${I18N.arenaName(game.arena.name)}`;
  const when = game.day ? t(game.phase === "night" ? "g.night" : "g.day", { day: game.day }) : t("g.waiting_start");
  const extra = party ? t("g.limits", { shots: plural(game.max_shots, "shot"), sips: plural(game.max_sips, "sip") }) : "";
  $("#game-status").textContent = `${t(party ? "g.mode_party" : "g.mode_classic")} ${when} ${t("g.alive", { alive: alive.length, total: game.participants.length })}${extra}`;
  $("#parade-btn").hidden = !party;
  const btn = $("#advance-btn");
  btn.hidden = party;  // party games move on from the stage card itself
  btn.disabled = game.status !== "in_progress";
  btn.textContent = game.status === "finished" ? t("g.over") : game.turn ? t("g.advance") : t("g.begin");

  if (party) renderStage(game, byId);
  else renderChoices(game, byId);
  renderRoster(game, party);
  const hint = document.querySelector(`[data-game="${game.id}"] + .hint`);
  if (hint) hint.textContent = (game.status === "finished" ? t("games.finished") : t("games.day", { n: game.day })) + (party ? t("games.party") : "");
  $("#sky").hidden = party;  // party games show the fallen on the night card and in the roster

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

function renderChoices(game, byId) {
  const cards = game.pending_choices.map((c) => `<article class="choice">
      <span class="who">${esc(byId[c.participant_id]?.name)}</span>
      <p class="prompt">${esc(c.prompt)}</p>
      <div class="options">${c.options.map((o) =>
        `<button data-choice="${c.id}" data-option="${esc(o.key)}">${esc(o.label)}</button>`).join("")}</div>
    </article>`).join("");
  $("#choices").innerHTML = cards || (game.status === "finished" ? victorPanel(game)
    : game.turn ? `<p class="waiting">${t("g.all_answered")}</p>` : "");
  bindChoiceButtons();
}

function bindChoiceButtons() {
  document.querySelectorAll("[data-choice]").forEach((b) =>
    b.addEventListener("click", () => run(() => busy(async () => {
      if (b.dataset.option === "roll") Sound.play("dice");
      await postJson(`/games/${currentGameId}/choices/${b.dataset.choice}`, { option: b.dataset.option });
      await renderGame();
    }))));
}

function renderRoster(game, party) {
  const order = [...game.participants].sort((a, b) => (b.alive - a.alive) || ((a.placement ?? 0) - (b.placement ?? 0)));
  $("#roster").innerHTML = order.map((p) => {
    const victor = p.placement === 1;
    const facts = [];
    if (party) {
      facts.push(recordText(game, p));
      facts.push(p.sober ? t("g.sober") : drinkText(p.sips, p.shots) || plural(0, "sip"));
    }
    if (p.kills && !party) facts.push(plural(p.kills, "kill"));
    if (!p.alive && p.death_cause) facts.push(p.death_cause);
    else if (!party && p.inventory.length) facts.push(p.inventory.map((i) => I18N.item(i)).join(", "));
    return `<div class="token ${p.alive ? "" : "dead"} ${victor ? "victor" : ""}">
      ${portrait(p)}
      <div>
        <div class="name"><span>${esc(p.name)}</span><span class="meta">${victor ? t("g.victor") : p.alive ? `${p.health} HP` : `#${p.placement ?? "?"}`}</span></div>
        <div class="bar"><i style="width:${Math.max(0, p.health)}%" class="${p.health < 35 ? "low" : ""}"></i></div>
        <div class="meta">${esc(facts.join(". "))}</div>
      </div>
    </div>`;
  }).join("");
}

// ---- the party stage: one big card for the whole room ----------------------------
const nextButton = (label = t("st.next")) => `<button class="primary stage-next" data-next>${esc(label)}</button>`;

function eventBlock(ev, byId) {
  if (!ev) return "";
  const who = ev.target ? byId[ev.target] : null;
  return `<section class="arena-event">
    ${who ? portrait(who, "small") : ""}
    <div><h4>${esc(ev.title)}</h4><p>${esc(ev.text)}</p>
    ${ev.lines?.length ? `<ul class="lines">${ev.lines.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>` : ""}</div>
  </section>`;
}

function stakeLine(rule, names) {
  const parts = [t("st.loser_drinks", { drink: drinkText(rule.loser_sips, rule.loser_shots) })];
  if (rule.winner_sips) parts.push(t("st.winner_drinks", { drink: drinkText(rule.winner_sips) }));
  if (rule.others_sips) parts.push(t("st.others_drink", { drink: drinkText(rule.others_sips) }));
  if (rule.give_sips) parts.push(t("st.give", { sips: plural(rule.give_sips, "sip") }));
  const text = parts.join("; ");
  return `<p class="stake-drinks"><strong>${esc(rule.title)}:</strong> ${esc(text.charAt(0).toUpperCase() + text.slice(1))}.</p>
    ${rule.note ? `<p class="stake-note">${esc(roleText(rule.note, names))}</p>` : ""}`;
}

function kindLabel(g) {
  return g.kind === "dice" ? t("st.kind_dice") : t(`card.${g.category}`);
}

function fighter(game, p, { cls = "", hp = p.health, badge = "", die = null } = {}) {
  return `<figure class="fighter ${cls}">
    ${portrait(p)}
    <figcaption>
      <span class="fighter-name">${esc(p.name)}</span>
      ${badge ? `<span class="badge">${esc(badge)}</span>` : ""}
      <span class="bar big"><i data-hp-to="${Math.max(0, p.health)}" style="width:${Math.max(0, hp)}%" class="${p.health < 35 ? "low" : ""}"></i></span>
      <span class="meta"><span data-hp-label>${Math.max(0, p.health)}</span> HP. ${esc(recordText(game, p))}</span>
      ${die || ""}
    </figcaption>
  </figure>`;
}

function renderStage(game, byId) {
  const st = game.stage;
  const el = $("#choices");
  if (!st) {
    el.innerHTML = `<article class="stage start">
      <h3 class="stage-title">${t("st.start_title")}</h3>
      <p class="stage-text">${t("st.start_text")}</p>
      <div class="faces">${game.participants.map((p) => portrait(p, "small")).join("")}</div>
      <div class="stage-actions"><button class="primary" data-parade>${t("st.parade")}</button>
        <button data-next>${t("st.skip_parade")}</button></div></article>`;
  } else if (st.type === "day") {
    el.innerHTML = `<article class="stage day">
      <h3 class="stage-title">${t("st.day", { day: st.day })}</h3>
      <p class="stage-text">${t("st.day_text", { hp: st.damage })}</p>
      ${eventBlock(st.event, byId)}
      <div class="stage-actions">${nextButton()}</div></article>`;
  } else if (st.type === "night") {
    const fallen = st.fallen.map((id) => byId[id]).filter(Boolean);
    el.innerHTML = `<article class="stage night">
      <h3 class="stage-title">${t("st.night", { day: st.day })}</h3>
      ${fallen.length ? `<p class="stage-kind">${t("st.fallen_today")}</p>
        <div class="faces fallen-faces">${fallen.map((p) => `<figure>${portrait(p)}<figcaption>${esc(p.name)}</figcaption></figure>`).join("")}</div>` : ""}
      <ul class="lines">${st.lines.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>
      ${eventBlock(st.event, byId)}
      <div class="stage-actions">${nextButton()}</div></article>`;
  } else if (st.type === "arena") {
    el.innerHTML = `<article class="stage arena">
      <p class="stage-kind">${t("st.event")}</p>
      ${eventBlock(st.event, byId)}
      <div class="stage-actions">${nextButton()}</div></article>`;
  } else if (st.type === "duel") {
    el.innerHTML = duelCard(game, st, byId);
  } else if (st.type === "result") {
    el.innerHTML = resultCard(game, st, byId) + (st.over ? victorPanel(game) : "");
    animateResult(st);
  }
  keepStageInView(st);
  el.querySelectorAll("[data-next]").forEach((b) => b.addEventListener("click", advanceGame));
  el.querySelectorAll("[data-parade]").forEach((b) => b.addEventListener("click", () => openParade(game)));
  bindChoiceButtons();
}

// On a TV the whole card should fit: bring it to the top when a new step starts.
let lastStageKey = null;
function keepStageInView(st) {
  const key = st ? `${st.type}:${st.choice_id ?? st.day}:${currentGameId}` : null;
  if (key === lastStageKey) return;
  const first = lastStageKey === null;
  lastStageKey = key;
  const card = $("#choices .stage");
  if (!card || first) return;
  const r = card.getBoundingClientRect();
  if (r.top < 0 || r.bottom > window.innerHeight) card.scrollIntoView({ block: "start", behavior: reduceMotion() ? "auto" : "smooth" });
}

function duelCard(game, st, byId) {
  const a = byId[st.a], b = byId[st.b], g = st.game;
  const names = { a: a.name, b: b.name };
  const opts = Object.fromEntries(st.options.map((o) => [o.key, o]));
  let actions;
  if (g.kind === "room") {
    actions = `<p class="who-won">${t("st.who_won")}</p>
      <div class="winner-buttons">${["a", "b"].map((k) =>
        `<button class="primary" data-choice="${st.choice_id}" data-option="${k}">${esc(opts[k].label)}</button>`).join("")}</div>`;
  } else {
    const skills = g.skills.length ? g.skills.map((s) => I18N.skill(s)).join(", ") : t("st.no_skills");
    actions = `<p class="roll-info">${esc(t("st.roll", { stat: I18N.stat(g.stat), skills }))}</p>
      <div class="stage-actions"><button class="primary roll" data-choice="${st.choice_id}" data-option="roll">${esc(opts.roll.label)}</button></div>`;
  }
  const swap = opts.swap ? `<button class="link" data-choice="${st.choice_id}" data-option="swap">${esc(t("st.swaps_left", { n: st.swaps_left }))}</button>` : "";
  return `<article class="stage duel ${st.finale ? "finale" : ""}">
    <p class="stage-kind">${esc(kindLabel(g))}</p>
    ${st.finale ? `<p class="finale-banner">${t("st.finale")}</p>` : ""}
    <div class="faceoff">${fighter(game, a)}<span class="vs">${t("st.vs")}</span>${fighter(game, b)}</div>
    <h3 class="game-title">${esc(g.title)}</h3>
    <p class="game-rules">${esc(g.text)}</p>
    ${g.both_sips ? `<p class="stake-note">${esc(t("st.both_sips", { drink: plural(g.both_sips, "sip") }))}</p>` : ""}
    <div class="stake">
      <span class="stake-label">${t("st.stake")}</span>
      ${st.finale ? "" : `<span class="stake-hp">${t("st.hp", { hp: st.damage })}</span>`}
      <div>${stakeLine(st.rule, names)}</div>
    </div>
    ${actions}
    <div class="stage-foot">${swap}<span class="hint inline keys">${t("st.keys")}</span></div>
  </article>`;
}

function dieFace(roll, statKey) {
  const skill = roll.skill ? t("st.roll_skill", { skill: roll.skill }) : "";
  return `<span class="die" data-final="${roll.die}">${roll.die}</span>
    <span class="roll-total">${roll.total}</span>
    <span class="meta">${esc(t("st.roll_line", { die: roll.die, stat: I18N.stat(statKey), sv: roll.stat, skill }))}</span>`;
}

function resultCard(game, st, byId) {
  const g = st.game;
  const winner = byId[st.winner], loser = byId[st.loser];
  const first = byId[st.a], second = byId[st.b];
  const side = (p) => {
    const won = p.id === winner.id;
    const die = st.rolls ? dieFace(st.rolls[p.id], g.stat) : null;
    return fighter(game, p, { cls: won ? "won" : st.died ? "lost dead" : "lost", die,
      badge: won ? t("st.wins") : st.died ? t("st.dies") : t("st.hp", { hp: st.damage }),
      hp: won || animated.has(st.choice_id) ? p.health : st.hp_before });
  };
  return `<article class="stage result ${st.died ? "died" : ""}">
    <p class="stage-kind">${esc(g.title)}</p>
    <div class="faceoff">${side(first)}<span class="vs">${t("st.vs")}</span>${side(second)}</div>
    <p class="result-text">${esc(st.text)}</p>
    ${st.crit ? `<p class="crit">${t("st.crit")}</p>` : ""}
    ${st.drinks.length || st.give ? `<ul class="lines">${st.drinks.map((l) => `<li>${esc(l)}</li>`).join("")}${st.give ? `<li>${esc(st.give)}</li>` : ""}</ul>` : ""}
    ${st.over ? "" : `<div class="stage-actions">${nextButton()}</div>`}
  </article>`;
}

// The first time a result is shown: roll the dice faces, then drain the loser's HP bar.
function animateResult(st) {
  if (animated.has(st.choice_id)) return;
  animated.add(st.choice_id);
  const bars = [...document.querySelectorAll(".stage.result .fighter.lost .bar i")];
  const drain = () => bars.forEach((bar) => { bar.style.width = `${bar.dataset.hpTo}%`; });
  const dice = [...document.querySelectorAll(".stage.result .die")];
  if (!dice.length || reduceMotion()) { requestAnimationFrame(() => requestAnimationFrame(drain)); return; }
  const started = performance.now();
  const spin = (now) => {
    const done = now - started > 900;
    dice.forEach((d) => { d.textContent = done ? d.dataset.final : 1 + Math.floor(Math.random() * 20); });
    if (!done) requestAnimationFrame(spin);
    else drain();
  };
  requestAnimationFrame(spin);
}

function advanceGame() {
  return run(() => busy(async () => {
    await api(`/games/${currentGameId}/advance`, { method: "POST" });
    await renderGame();
  }));
}

function victorPanel(game) {
  const party = game.mode === "party";
  const victor = game.participants.find((p) => p.placement === 1);
  const head = victor
    ? `${portrait(victor)}<div><p class="victor-name">${esc(victor.name)}</p>
       <p>${esc(t("v.victor_of", { game: game.name }))}${victor.kills && !party ? esc(t("v.with_kills", { kills: plural(victor.kills, "kill") })) : ""}.</p></div>`
    : `<div><p class="victor-name">${t("v.none")}</p><p>${t("v.none_text")}</p></div>`;
  if (!party) return `<section class="victor-panel">${head}</section>`;
  const tab = [...game.participants].sort((a, b) => (a.placement ?? 99) - (b.placement ?? 99));
  return `<section class="victor-panel">${head}</section>
    <h3>${t("v.tab")}</h3>
    <table><tr><th>${t("th.place")}</th><th>${t("th.player")}</th><th>${t("th.record")}</th><th>${t("th.shots")}</th><th>${t("th.sips")}</th></tr>
    ${tab.map((p) => `<tr><td class="num">${p.placement ?? "?"}</td><td>${esc(p.name)}${p.sober ? ` <span class="hint inline">${t("g.sober")}</span>` : ""}</td>
      <td>${esc(recordText(game, p))}</td><td class="num">${p.shots}</td><td class="num">${p.sips}</td></tr>`).join("")}</table>`;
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
  if (kinds.has("duel")) Sound.play("clash", 0.1);
  if (kinds.has("hit")) Sound.play("hit", game.stage?.rolls ? 1.0 : 0.15);
  if (kinds.has("arena")) Sound.play("escape", 0.2);
  if (kinds.has("hazard")) Sound.play("fate", 0.1);
  if (kinds.has("drink")) Sound.play("drink", 0.6);
  if (deaths.length) setTimeout(() => queueFallen(deaths), game.stage?.rolls ? 1300 : 500);
  if (kinds.has("victory")) Sound.play("victory", deaths.length ? deaths.length * 2.8 + 0.9 : 0.3);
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

$("#advance-btn").addEventListener("click", advanceGame);
$("#delete-game-btn").addEventListener("click", () => run(async () => {
  if (!currentGame || !confirm(t("games.confirm_one", { name: currentGame.name }))) return;
  await api(`/games/${currentGame.id}`, { method: "DELETE" });
  currentGameId = null; currentGame = null;
  $("#game-view").hidden = true;
  await loadGames();
}));
$("#clear-games").addEventListener("click", () => run(async () => {
  const games = await api("/games");
  if (!games.length || !confirm(t("games.confirm_all", { n: games.length }))) return;
  await api("/games", { method: "DELETE" });
  currentGameId = null; currentGame = null;
  $("#game-view").hidden = true;
  await loadGames();
}));
$("#parade-btn").addEventListener("click", () => currentGame && openParade(currentGame));

// ---- the parade of tributes ---------------------------------------------------
// One card per tribute: portrait, facts, stats, skills, and the bio read out loud by the
// browser's own speech synthesis (no audio files, nothing sent anywhere).
const parade = { list: [], i: 0, game: null, voiceOn: true, timer: null };
try { parade.voiceOn = localStorage.getItem("hg-voice") !== "0"; } catch {}

function paradeVoice() {
  if (!("speechSynthesis" in window)) return null;
  const voices = speechSynthesis.getVoices();
  const lang = I18N.lang;
  return voices.find((v) => v.lang.toLowerCase().startsWith(lang) && /google|natural|online/i.test(v.name))
    || voices.find((v) => v.lang.toLowerCase().startsWith(lang)) || null;
}
if ("speechSynthesis" in window) speechSynthesis.addEventListener?.("voiceschanged", () => { if (!$("#parade").hidden) syncVoiceButton(); });

function syncVoiceButton() {
  const voice = paradeVoice();
  const btn = $("#parade-voice");
  btn.disabled = !voice;
  btn.setAttribute("aria-pressed", String(parade.voiceOn && !!voice));
  btn.textContent = parade.voiceOn && voice ? t("pa.voice_on") : t("pa.voice_off");
  $("#parade-voice-note").hidden = !!voice;
  $("#parade-voice-note").textContent = t("pa.no_voice");
}

function openParade(game) {
  parade.game = game;
  parade.list = [...game.participants].sort((a, b) => a.id - b.id);
  parade.i = 0;
  $("#parade").hidden = false;
  syncVoiceButton();
  showParadeCard();
}

function closeParade() {
  clearTimeout(parade.timer);
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  $("#parade").hidden = true;
}

function showParadeCard() {
  clearTimeout(parade.timer);
  const p = parade.list[parade.i];
  const n = parade.list.length;
  $("#parade-counter").textContent = t("pa.counter", { i: parade.i + 1, n });
  $("#parade-portrait").outerHTML = portrait(p).replace('class="portrait"', 'id="parade-portrait" class="portrait"');
  $("#parade-name").textContent = p.name;
  const facts = [p.age != null && plural(p.age, "year"), p.height_cm && t("pa.height", { h: p.height_cm })].filter(Boolean);
  $("#parade-facts").textContent = facts.join(", ");
  $("#parade-bio").textContent = p.bio;
  $("#parade-stats").innerHTML = STATS.map((s) => `<div><dt>${esc(I18N.stat(s))}</dt>
    <dd><span class="bar"><i style="width:${p.stats[s] * 10}%"></i></span><span class="num">${p.stats[s]}</span></dd></div>`).join("");
  $("#parade-skills").innerHTML = p.skills.length ? p.skills.map((s) => `<span class="chip">${esc(I18N.skill(s))}</span>`).join("")
    : `<span class="hint inline">${t("trib.no_skills")}</span>`;
  $("#parade-prev").disabled = parade.i === 0;
  const last = parade.i === n - 1;
  const begins = last && parade.game.turn === 0;
  $("#parade-next").textContent = begins ? t("pa.begin") : last ? t("pa.close") : t("pa.next");
  $("#parade-next").focus();
  Sound.play("drum");
  speakTribute(p);
}

function speakTribute(p) {
  if (!("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const voice = paradeVoice();
  if (!parade.voiceOn || !voice) return;
  const facts = [p.age != null && t("pa.say_age", { age: plural(p.age, "year") }),
                 p.height_cm && t("pa.say_height", { h: plural(p.height_cm, "cm") })].filter(Boolean).join(", ");
  const text = t("pa.say", { i: parade.i + 1, name: p.name, facts, bio: p.bio }).replace(/\.\s*\./g, ".");
  const u = new SpeechSynthesisUtterance(text);
  u.voice = voice;
  u.lang = voice.lang;
  u.rate = 0.95;
  const index = parade.i;
  u.onend = () => {  // read the next tribute automatically, unless it's the last one
    if (!$("#parade").hidden && parade.i === index && index < parade.list.length - 1) {
      parade.timer = setTimeout(() => { parade.i += 1; showParadeCard(); }, 1400);
    }
  };
  setTimeout(() => speechSynthesis.speak(u), 450);  // after the drum
}

$("#parade-next").addEventListener("click", () => {
  if (parade.i < parade.list.length - 1) { parade.i += 1; showParadeCard(); return; }
  const begin = parade.game.turn === 0;
  closeParade();
  if (begin && parade.game.id === currentGameId) advanceGame();
});
$("#parade-prev").addEventListener("click", () => { if (parade.i > 0) { parade.i -= 1; showParadeCard(); } });
$("#parade-skip").addEventListener("click", closeParade);
$("#parade-voice").addEventListener("click", () => {
  parade.voiceOn = !parade.voiceOn;
  try { localStorage.setItem("hg-voice", parade.voiceOn ? "1" : "0"); } catch {}
  syncVoiceButton();
  if (parade.voiceOn) speakTribute(parade.list[parade.i]);
  else { clearTimeout(parade.timer); speechSynthesis.cancel(); }
});

// ---- keyboard: the host runs the party from the laptop --------------------------
document.addEventListener("keydown", (e) => {
  if (e.target.closest("input, textarea, select") || e.ctrlKey || e.metaKey || e.altKey) return;
  if (!$("#parade").hidden) {
    if (e.key === "Escape") closeParade();
    if (e.key === "ArrowRight") $("#parade-next").click();
    if (e.key === "ArrowLeft") $("#parade-prev").click();
    return;
  }
  if (currentTab !== "games" || $("#game-view").hidden || !$("#fallen").hidden) return;
  const click = (sel) => { const b = document.querySelector(sel); if (b && !b.disabled) { e.preventDefault(); b.click(); } };
  if (e.key === " " || e.key === "ArrowRight") { if (!e.target.closest("button")) click("#choices [data-next]"); }
  else if (e.key === "1") click('#choices [data-option="a"]');
  else if (e.key === "2") click('#choices [data-option="b"]');
  else if (e.key === "r" || e.key === "R" || e.key === "к" || e.key === "К") click('#choices [data-option="roll"]');
});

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
