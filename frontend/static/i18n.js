// Interface language: Ukrainian by default, English as the alternative.
// Game texts (feed, fate cards, events) come from the server in each game's own language.

const I18N = (() => {
  const DICT = {
    en: {
      "title": "Hunger Games Simulator", "lang.switch": "УКР", "lang.switch_title": "Українською",
      "nav.tributes": "Tributes", "nav.arenas": "Arenas", "nav.events": "Events", "nav.new_game": "New game", "nav.games": "Games",
      "sound.on": "Sound on", "sound.off": "Sound off",
      // tributes
      "trib.add_title": "Reap a tribute", "trib.list_title": "The tributes",
      "f.name": "Name", "f.age": "Age", "f.gender": "Gender", "f.height": "Height (cm)", "f.bio": "Bio", "f.photo": "Photo",
      "f.bio_placeholder": "Grew up in a village, hunts with a bow, very quiet. Can't swim.",
      "trib.hint_ai": "{reader} reads this to set stats and skills. Strengths, weaknesses, quirks, everything counts.",
      "trib.hint_keywords": "Keyword rules (English or Ukrainian) read this to set stats and skills. Strengths, weaknesses, quirks, everything counts.",
      "trib.add": "Add tribute", "trib.preview": "Preview stats", "trib.none": "No tributes yet. Write a bio above to add the first one.",
      "trib.bio_first": "Write a bio first",
      "th.name": "Name", "th.age": "Age", "th.height": "Height", "th.bio": "Bio", "th.skills_why": "Skills / why", "th.skills": "skills",
      "trib.no_skills": "no skills", "trib.read_by": "read by {who}", "btn.regenerate": "Regenerate", "btn.delete": "Delete",
      "reader.claude": "Claude", "reader.gemini": "Gemini", "reader.keywords": "keyword rules", "reader.hand": "hand",
      "reader.builtin": "built-in events",
      // arenas
      "arenas.title": "Arenas", "th.arena": "Name", "th.terrain": "Terrain", "th.climate": "Climate", "th.water": "Water",
      "th.water_safety": "Water safety", "th.food": "Food", "th.hazard_freq": "Hazard freq.", "th.hazards": "Hazards",
      "th.features": "Features",
      // events tab
      "ev.tasks_title": "Challenges, dares and toasts",
      "ev.tasks_hint": "Challenges and dares are how players escape a fate; toasts are drunk by everyone between phases. Add your own in-jokes here.",
      "ev.content_lang": "Content language", "ev.kind": "Kind", "ev.text": "Text",
      "ev.text_placeholder": "Call Misha \"Your Excellency\" until the next phase.",
      "ev.vs_label": "Against another player (challenges)", "ev.sips_label": "Sips (toasts)", "ev.add": "Add",
      "kind.dare": "Dare", "kind.challenge": "Challenge", "kind.toast": "Toast (everyone drinks)",
      "kinds.challenge": "Challenges", "kinds.dare": "Dares", "kinds.toast": "Toasts",
      "ev.on_count": "{on} of {total} on", "ev.vs": "vs another player", "ev.each": "{sips} each", "ev.yours": "yours", "ev.on": "on",
      "ev.events_title": "Events",
      "ev.events_hint": "Used by the built-in Gamemaker in party mode. Switch off the ones you don't like. To write your own, use the format in backend/app/seed/events.py and send it to POST /api/content/events (try it at localhost:8000/docs).",
      "ev.events_on": "{on} of {total} events on", "th.event": "Event", "th.when": "When", "th.options": "Options",
      "phase.day": "day", "phase.night": "night", "phase.any": "any time",
      "other.any": "with anyone", "other.ally": "with an ally", "other.rival": "with a rival",
      "danger.0": "harmless", "danger.1": "risky", "danger.2": "dangerous", "danger.3": "deadly",
      // new game
      "ng.title": "Start the Games", "ng.default_name": "The Games", "ng.arena": "Arena", "ng.mode": "Mode",
      "ng.mode_classic": "Classic: built-in events, works offline",
      "ng.mode_party": "Party: drinking game with fates, challenges and dares",
      "ng.locale": "Game language", "ng.party_rules": "Party rules", "ng.gamemaker": "Gamemaker",
      "ng.target_days": "Planned length (days)", "ng.max_shots": "Max shots per player",
      "ng.max_sips": "Max sips per player, then water", "ng.adults": "All players are of legal drinking age",
      "ng.seed": "Seed (optional)", "ng.start": "Start the Games",
      "ng.help_classic": "Pick 2–12 tributes. Tick \"you decide\" for the ones whose choices you'll make; the rest are bots.",
      "ng.help_party": "Pick 2–12 players. Everyone is a real player; tick \"sober\" for anyone who isn't drinking.",
      "th.enter": "Enter", "th.tribute": "Tribute", "th.you_decide": "You decide", "th.sober": "Sober",
      "ng.sober_title": "Drinks become non-alcoholic", "ng.selected": "{n}/{max} selected",
      "ng.no_key": " (no API key set)", "provider.builtin": "Built-in events (no AI)",
      // games
      "games.title": "Games", "games.none": "No games yet. Start one from \"New game\".", "games.finished": "finished",
      "games.day": "day {n}", "games.party": ", party",
      "g.mode_party": "Party mode.", "g.mode_classic": "Classic mode.", "g.waiting_start": "The tributes wait on their plates.",
      "g.day": "Day {day}.", "g.night": "Night {day}.", "g.alive": "{alive} of {total} alive.",
      "g.gamemaker": " Gamemaker: {name}.", "g.limits": " Limits: {shots} and {sips} each.",
      "g.over": "The Games are over", "g.advance": "Advance to the next phase", "g.begin": "Begin the Games",
      "g.deciding": "The Gamemaker is deciding…", "g.deciding_s": "The Gamemaker is deciding… {s}s",
      "g.still": "Still deciding… {s}s. AI can be slow; hang on.",
      "g.timeout": "The Gamemaker took too long to answer. Try again; if it keeps happening, check `docker compose logs backend`.",
      "g.kind_escape": "Fate: escape it or accept it", "g.kind_judge": "The room decides",
      "g.all_answered": "Everyone has answered. Advance when the room is ready.",
      "g.sober": "sober", "g.victor": "Victor", "g.no_fallen": "No one has fallen yet.", "g.fallen_label": "The fallen",
      "g.tributes": "Tributes", "g.feed": "Arena feed",
      "v.victor_of": "Victor of {game}", "v.with_kills": ", with {kills}", "v.none": "No victor", "v.none_text": "The arena took everyone.",
      "v.tab": "The final tab", "th.player": "Player", "th.shots": "Shots", "th.sips": "Sips", "th.place": "Placement",
    },
    uk: {
      "title": "Симулятор Голодних ігор", "lang.switch": "EN", "lang.switch_title": "English",
      "nav.tributes": "Трибути", "nav.arenas": "Арени", "nav.events": "Події", "nav.new_game": "Нова гра", "nav.games": "Ігри",
      "sound.on": "Звук увімк.", "sound.off": "Звук вимк.",
      "trib.add_title": "Новий трибут", "trib.list_title": "Трибути",
      "f.name": "Ім'я", "f.age": "Вік", "f.gender": "Стать", "f.height": "Зріст (см)", "f.bio": "Біографія", "f.photo": "Фото",
      "f.bio_placeholder": "Виросла в селі, полює з луком, дуже тиха. Не вміє плавати.",
      "trib.hint_ai": "{reader} читає біографію і визначає характеристики та навички. Важить усе: сильні сторони, слабкості, дивацтва.",
      "trib.hint_keywords": "Біографію розбирають правила за ключовими словами (українською чи англійською) і визначають характеристики та навички. Важить усе: сильні сторони, слабкості, дивацтва.",
      "trib.add": "Додати трибута", "trib.preview": "Переглянути характеристики",
      "trib.none": "Трибутів ще немає. Напишіть біографію вище, щоб додати першого.",
      "trib.bio_first": "Спершу напишіть біографію",
      "th.name": "Ім'я", "th.age": "Вік", "th.height": "Зріст", "th.bio": "Біографія", "th.skills_why": "Навички / чому",
      "th.skills": "навички",
      "trib.no_skills": "без навичок", "trib.read_by": "розібрано: {who}", "btn.regenerate": "Перерахувати", "btn.delete": "Видалити",
      "reader.claude": "Claude", "reader.gemini": "Gemini", "reader.keywords": "ключові слова", "reader.hand": "вручну",
      "reader.builtin": "вбудовані події",
      "arenas.title": "Арени", "th.arena": "Назва", "th.terrain": "Місцевість", "th.climate": "Клімат", "th.water": "Вода",
      "th.water_safety": "Чистота води", "th.food": "Їжа", "th.hazard_freq": "Частота небезпек", "th.hazards": "Небезпеки",
      "th.features": "Особливості",
      "ev.tasks_title": "Виклики, дії та тости",
      "ev.tasks_hint": "Виклики й дії — це способи уникнути долі; тости п'ють усі між фазами. Додайте сюди свої внутрішні жарти.",
      "ev.content_lang": "Мова вмісту", "ev.kind": "Тип", "ev.text": "Текст",
      "ev.text_placeholder": "Називати Мішу «Ваша світлість» до наступної фази.",
      "ev.vs_label": "Проти іншого гравця (для викликів)", "ev.sips_label": "Ковтки (для тостів)", "ev.add": "Додати",
      "kind.dare": "Дія", "kind.challenge": "Виклик", "kind.toast": "Тост (п'ють усі)",
      "kinds.challenge": "Виклики", "kinds.dare": "Дії", "kinds.toast": "Тости",
      "ev.on_count": "увімкнено {on} з {total}", "ev.vs": "проти іншого гравця", "ev.each": "{sips} кожному", "ev.yours": "ваше",
      "ev.on": "увімк.",
      "ev.events_title": "Події",
      "ev.events_hint": "Їх використовує вбудований Розпорядник у режимі вечірки. Вимкніть ті, що не подобаються. Щоб написати власні, скористайтеся форматом із backend/app/seed/events.py і надішліть на POST /api/content/events (спробуйте на localhost:8000/docs).",
      "ev.events_on": "увімкнено {on} з {total} подій", "th.event": "Подія", "th.when": "Коли", "th.options": "Варіанти",
      "phase.day": "день", "phase.night": "ніч", "phase.any": "будь-коли",
      "other.any": "з будь-ким", "other.ally": "із союзником", "other.rival": "із суперником",
      "danger.0": "безпечна", "danger.1": "ризикована", "danger.2": "небезпечна", "danger.3": "смертельна",
      "ng.title": "Почати Ігри", "ng.default_name": "Ігри", "ng.arena": "Арена", "ng.mode": "Режим",
      "ng.mode_classic": "Класичний: вбудовані події, працює офлайн",
      "ng.mode_party": "Вечірка: гра з алкоголем, долями, викликами й діями",
      "ng.locale": "Мова гри", "ng.party_rules": "Правила вечірки", "ng.gamemaker": "Розпорядник",
      "ng.target_days": "Запланована тривалість (днів)", "ng.max_shots": "Максимум шотів на гравця",
      "ng.max_sips": "Максимум ковтків на гравця, далі вода", "ng.adults": "Усім гравцям уже можна вживати алкоголь",
      "ng.seed": "Сід (необов'язково)", "ng.start": "Почати Ігри",
      "ng.help_classic": "Оберіть 2–12 трибутів. Позначте «Ви вирішуєте» для тих, за кого обиратимете самі; решта — боти.",
      "ng.help_party": "Оберіть 2–12 гравців. Усі грають самі; позначте «Без алкоголю» для тих, хто не п'є.",
      "th.enter": "Участь", "th.tribute": "Трибут", "th.you_decide": "Ви вирішуєте", "th.sober": "Без алкоголю",
      "ng.sober_title": "Напої стають безалкогольними", "ng.selected": "обрано {n}/{max}",
      "ng.no_key": " (немає API-ключа)", "provider.builtin": "Вбудовані події (без ШІ)",
      "games.title": "Ігри", "games.none": "Ігор ще немає. Почніть нову на вкладці «Нова гра».", "games.finished": "завершено",
      "games.day": "день {n}", "games.party": ", вечірка",
      "g.mode_party": "Режим вечірки.", "g.mode_classic": "Класичний режим.", "g.waiting_start": "Трибути чекають на платформах.",
      "g.day": "День {day}.", "g.night": "Ніч {day}.", "g.alive": "Живих: {alive} з {total}.",
      "g.gamemaker": " Розпорядник: {name}.", "g.limits": " Ліміти: {shots} і {sips} на гравця.",
      "g.over": "Ігри завершено", "g.advance": "Наступна фаза", "g.begin": "Почати Ігри",
      "g.deciding": "Розпорядник вирішує…", "g.deciding_s": "Розпорядник вирішує… {s} с",
      "g.still": "Досі вирішує… {s} с. ШІ буває повільним, зачекайте.",
      "g.timeout": "Розпорядник відповідав надто довго. Спробуйте ще раз; якщо повторюється, перевірте `docker compose logs backend`.",
      "g.kind_escape": "Доля: уникнути чи прийняти", "g.kind_judge": "Вирішує кімната",
      "g.all_answered": "Усі відповіли. Переходьте далі, коли кімната готова.",
      "g.sober": "без алкоголю", "g.victor": "Перемога", "g.no_fallen": "Ще ніхто не загинув.", "g.fallen_label": "Полеглі",
      "g.tributes": "Трибути", "g.feed": "Стрічка арени",
      "v.victor_of": "Перемога в грі «{game}»", "v.with_kills": ", {kills}", "v.none": "Без переможця",
      "v.none_text": "Арена забрала всіх.",
      "v.tab": "Підсумковий рахунок", "th.player": "Гравець", "th.shots": "Шоти", "th.sips": "Ковтки", "th.place": "Місце",
    },
  };

  const NAMES = {
    uk: {
      stat: { strength: "сила", agility: "спритність", intelligence: "інтелект", charisma: "харизма", survival: "виживання", stealth: "скритність" },
      statShort: { strength: "СИЛ", agility: "СПР", intelligence: "ІНТ", charisma: "ХАР", survival: "ВИЖ", stealth: "СКР" },
      skill: {
        archery: "стрільба з лука", knives: "ножі", spear: "спис", fighting: "рукопашний бій", running: "біг",
        swimming: "плавання", climbing: "лазіння", camouflage: "маскування", tracking: "вистежування", hunting: "полювання",
        trapping: "пастки", foraging: "збиральництво", botany: "ботаніка", medicine: "медицина", navigation: "орієнтування",
        cold_resistance: "стійкість до холоду", persuasion: "переконання",
      },
      item: {
        bow: "лук", spear: "спис", axe: "сокира", knife: "ніж", water_bottle: "пляшка води", iodine: "йод",
        food_pack: "пайок", first_aid: "аптечка", rope: "мотузка", sleeping_bag: "спальник", "mutt fang": "ікло мутанта",
      },
      terrain: { forest: "ліс", desert: "пустеля", tundra: "тундра", urban: "місто", island: "острови", jungle: "джунглі" },
      climate: { temperate: "помірний", hot: "спекотний", cold: "холодний", humid: "вологий" },
      feature: {
        cornucopia: "Ріг достатку", lake: "озеро", river: "річка", trees: "дерева", oasis: "оаза", ruins: "руїни",
        caves: "печери", frozen_lake: "замерзле озеро", buildings: "будівлі", sewers: "каналізація", beach: "пляж",
      },
      hazard: {
        wildfire: "пожежа", flood: "повінь", mutts: "мутанти", poison_fog: "отруйний туман", sandstorm: "піщана буря",
        blizzard: "хуртовина", killer_wasps: "оси-вбивці", earthquake: "землетрус", tidal_wave: "хвиля",
        collapsing_buildings: "обвал будівель",
      },
      arena: {
        "Whispering Pines": ["Шепітні Сосни", "Густий ліс з озером у самому серці. Їжі вдосталь, якщо знати, де шукати."],
        "Scorched Dunes": ["Випалені Дюни", "Безкрая пустеля. Вода тут — найцінніше, що є на арені."],
        "Frostfang Tundra": ["Тундра Крижаного Ікла", "Замерзлі рівнини й крижані печери. Без укриття ночі вбивають."],
        "Drowned City": ["Затоплене Місто", "Напівзатоплене зруйноване місто. Канали манять, але вода в них брудна."],
        "Tidal Archipelago": ["Приливний Архіпелаг", "Маленькі острови, з'єднані мілинами, що зникають під час припливу."],
        "Venom Jungle": ["Отруйні Джунглі", "Вологі джунглі, повні фруктів і всього, що хоче тебе з'їсти."],
      },
    },
  };

  // Backend messages (English) shown in the error bar
  const SERVER_UK = [
    [/^Party mode is a drinking game/, "Режим вечірки — це гра з алкоголем: підтвердіть, що всім гравцям уже можна пити."],
    [/^A game needs 2 to 12 tributes/, "У грі має бути від 2 до 12 трибутів."],
    [/^Tribute has taken part in a game/, "Цей трибут уже брав участь у грі, його не можна видалити."],
    [/^Built-in content can be switched off/, "Вбудований вміст можна вимкнути, але не видалити (після перезапуску він повернеться)."],
    [/^The game is over/, "Гру завершено."],
    [/still have to decide/, "Ще не всі гравці зробили вибір."],
    [/^Upload a JPEG/, "Завантажте зображення JPEG, PNG, WEBP або GIF."],
    [/^Max \d+ MB/, "Файл завеликий."],
    [/^The Gamemaker \((.+?)\) failed, try again: (.*)$/, "Розпорядник ($1) не впорався, спробуйте ще раз: $2"],
    [/isn't set up as a Gamemaker/, "Цей Розпорядник не налаштований: потрібен API-ключ."],
    [/already exists/, "Такий запис уже існує."],
  ];

  let lang = "uk";
  try { lang = localStorage.getItem("hg-lang") || "uk"; } catch {}
  if (!DICT[lang]) lang = "uk";

  const fill = (s, vars) => s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
  const name = (group, key) => NAMES[lang]?.[group]?.[key] ?? String(key).replaceAll("_", " ");

  function plural(n, unit) {
    if (lang === "uk") {
      const forms = { sip: ["ковток", "ковтки", "ковтків"], shot: ["шот", "шоти", "шотів"], kill: ["вбивство", "вбивства", "вбивств"] }[unit];
      const i = n % 10 === 1 && n % 100 !== 11 ? 0 : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? 1 : 2;
      return `${n} ${forms[i]}`;
    }
    return `${n} ${unit}${n === 1 ? "" : "s"}`;
  }

  function apply(root = document) {
    document.documentElement.lang = lang;
    document.title = t("title");
    root.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
    root.querySelectorAll("[data-i18n-placeholder]").forEach((el) => (el.placeholder = t(el.dataset.i18nPlaceholder)));
    root.querySelectorAll("[data-i18n-title]").forEach((el) => (el.title = t(el.dataset.i18nTitle)));
    root.querySelectorAll("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.i18nAria)));
  }

  function t(key, vars = {}) {
    return fill(DICT[lang][key] ?? DICT.en[key] ?? key, vars);
  }

  return {
    t, plural, apply,
    get lang() { return lang; },
    set(next) { lang = DICT[next] ? next : "uk"; try { localStorage.setItem("hg-lang", lang); } catch {} apply(); },
    stat: (k) => name("stat", k), statShort: (k) => NAMES[lang]?.statShort?.[k] ?? k.slice(0, 3).toUpperCase(),
    skill: (k) => name("skill", k), item: (k) => name("item", k), terrain: (k) => name("terrain", k),
    climate: (k) => name("climate", k), feature: (k) => name("feature", k), hazard: (k) => name("hazard", k),
    arenaName: (n) => NAMES[lang]?.arena?.[n]?.[0] ?? n,
    arenaDesc: (n, d) => NAMES[lang]?.arena?.[n]?.[1] ?? d,
    serverError(msg) {
      if (lang !== "uk") return msg;
      for (const [re, uk] of SERVER_UK) if (re.test(msg)) return uk.includes("$") ? msg.replace(re, uk) : uk;
      return msg;
    },
  };
})();
