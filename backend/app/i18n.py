"""Game texts in English and Ukrainian.

Each game has a locale ("en" | "uk"); everything the engine writes into the feed, fate
cards and choices goes through t(). Missing Ukrainian keys fall back to English.

Ukrainian style rules (so texts work for any tribute):
- narrative present tense: Ukrainian past tense depends on gender ("отримав/отримала")
- names stay in the nominative: we can't decline arbitrary names, so sentences are built
  around that ("Під ударом — {name}", "Вбивця — {name}")
"""

import string

LOCALES = ("en", "uk")
AI_LANGUAGE = {"en": "English", "uk": "Ukrainian"}


class _Safe(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def fmt(template: str, /, **kw) -> str:
    return string.Formatter().vformat(template, (), _Safe(kw))


# ---- plurals ----------------------------------------------------------------------

_UNITS = {
    "en": {"sip": ("sip", "sips"), "shot": ("shot", "shots"), "kill": ("kill", "kills"),
           "tribute": ("tribute", "tributes")},
    "uk": {"sip": ("ковток", "ковтки", "ковтків"), "shot": ("шот", "шоти", "шотів"),
           "kill": ("вбивство", "вбивства", "вбивств"), "tribute": ("трибут", "трибути", "трибутів")},
}


def plural(locale: str, n: int, unit: str) -> str:
    if locale == "uk":
        one, few, many = _UNITS["uk"][unit]
        if n % 10 == 1 and n % 100 != 11:
            word = one
        elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            word = few
        else:
            word = many
    else:
        one, many = _UNITS["en"][unit]
        word = one if n == 1 else many
    return f"{n} {word}"


def amount(locale: str, sips: int, shots: int) -> str:
    parts = []
    if shots:
        parts.append(plural(locale, shots, "shot"))
    if sips:
        parts.append(plural(locale, sips, "sip"))
    return " + ".join(parts)


# ---- names of things ----------------------------------------------------------------

ITEMS_UK = {
    "bow": "лук", "spear": "спис", "axe": "сокира", "knife": "ніж", "water_bottle": "пляшка води",
    "iodine": "йод", "food_pack": "пайок", "first_aid": "аптечка", "rope": "мотузка",
    "sleeping_bag": "спальник", "mutt fang": "ікло мутанта",
}

SKILLS_UK = {
    "archery": "стрільба з лука", "knives": "ножі", "spear": "спис", "fighting": "рукопашний бій",
    "running": "біг", "swimming": "плавання", "climbing": "лазіння", "camouflage": "маскування",
    "tracking": "вистежування", "hunting": "полювання", "trapping": "пастки", "foraging": "збиральництво",
    "botany": "ботаніка", "medicine": "медицина", "navigation": "орієнтування", "cold_resistance": "стійкість до холоду",
    "persuasion": "переконання",
}

STATS_UK = {"strength": "Сила", "agility": "Спритність", "intelligence": "Інтелект", "charisma": "Харизма",
            "survival": "Виживання", "stealth": "Скритність"}

ARENAS_UK = {
    "Whispering Pines": ("Шепітні Сосни", "Густий ліс з озером у самому серці. Їжі вдосталь, якщо знати, де шукати."),
    "Scorched Dunes": ("Випалені Дюни", "Безкрая пустеля. Вода тут — найцінніше, що є на арені."),
    "Frostfang Tundra": ("Тундра Крижаного Ікла", "Замерзлі рівнини й крижані печери. Без укриття ночі вбивають."),
    "Drowned City": ("Затоплене Місто", "Напівзатоплене зруйноване місто. Канали манять, але вода в них брудна."),
    "Tidal Archipelago": ("Приливний Архіпелаг", "Маленькі острови, з'єднані мілинами, що зникають під час припливу."),
    "Venom Jungle": ("Отруйні Джунглі", "Вологі джунглі, повні фруктів і всього, що хоче тебе з'їсти."),
}

HAZARDS_UK = {  # key -> (announcement, name, death cause)
    "wildfire": ("Стіна вогню проноситься ареною!", "пожежа", "Згорає в пожежі"),
    "flood": ("Раптова повінь затоплює долини!", "повінь", "Тоне в повені"),
    "mutts": ("Чути виття. Розпорядники випустили мутантів!", "мутанти", "Розірвано мутантами"),
    "poison_fog": ("Насувається густий отруйний туман.", "отруйний туман", "Задуха в отруйному тумані"),
    "sandstorm": ("Сліпуча піщана буря мчить дюнами.", "піщана буря", "Поховано піщаною бурею"),
    "blizzard": ("Налітає хуртовина, температура падає.", "хуртовина", "Замерзає в хуртовині"),
    "killer_wasps": ("З гнізда вилітає рій отруйних ос.", "оси-вбивці", "Смертельні укуси ос"),
    "earthquake": ("Земля сильно трясеться, падає каміння.", "землетрус", "Розчавлено під час землетрусу"),
    "tidal_wave": ("Велетенська хвиля накриває острів!", "хвиля", "Змито хвилею"),
    "collapsing_buildings": ("По всьому місту завалюються будинки.", "обвал", "Розчавлено уламками"),
}

SPOTS_UK = {"high in a tree": "високо на дереві", "in a hidden cave": "у схованій печері",
            "under a pile of leaves": "під купою листя", "in a ditch": "у рові"}


def item_name(locale: str, key: str) -> str:
    if locale == "uk":
        return ITEMS_UK.get(key, key.replace("_", " "))
    return key.replace("_", " ")


def stat_name(locale: str, stat: str) -> str:
    return STATS_UK.get(stat, stat) if locale == "uk" else stat.title()


def arena_name(locale: str, name: str) -> str:
    return ARENAS_UK.get(name, (name,))[0] if locale == "uk" else name


def arena_description(locale: str, name: str, description: str | None) -> str | None:
    return ARENAS_UK[name][1] if locale == "uk" and name in ARENAS_UK else description


# ---- messages -----------------------------------------------------------------------

MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        # shared
        "games_begin": "The Games begin in {arena}. {count} rise into the arena.",
        "phase_header": "--- {phase} {day} ---",
        "phase.day": "Day", "phase.night": "Night",
        "cannon": "A cannon fires. {name} has fallen ({cause}).",
        "victory": "{name} is the victor of the Games!",
        "no_victor": "No one survived. The Capitol is not amused.",
        "finale": "The Gamemakers have grown impatient. The arena closes in.",
        "finale_cause": "Taken by the Gamemakers' finale",
        "hazard_escape": "{name} escapes the {hazard}.",
        "hazard_hurt": "{name} is badly hurt by the {hazard}.",
        "cause_dehydration": "Died of dehydration",
        "cause_starved": "Starved to death",
        # fights (classic)
        "fight_with": " with a {weapon}", "fight_bare": " with bare hands",
        "fight_win": "{winner} overpowers {loser}{how}.",
        "fight_wound": "{winner} wounds {loser}{how}, and {loser} escapes, bleeding.",
        "cause_killed_by": "Killed by {winner}{how}",
        "cause_wounds_after_fight": "Died of wounds after fighting {loser}",
        # party
        "lies_low": "{name} lies low this {phase}.",
        "esc_accept": "Accept fate and drink {drink}", "esc_accept_free": "Accept fate",
        "esc_pay": "Pay {drink} to escape",
        "esc_challenge": "Challenge: {text}", "esc_challenge_vs": "Challenge vs {opponent}: {text}",
        "esc_dare": "Dare: {text}",
        "esc_prompt": "{fate} What will {name} do?",
        "danger_death": "{name} is in mortal danger…", "danger_injury": "{name} is about to get hurt…",
        "reason_accepted": "accepted fate: {cause}", "reason_paid": "paid to escape fate",
        "reason_failed_challenge": "failed the challenge", "reason_failed_dare": "refused the dare",
        "reason_gamemaker": "the Gamemaker says so",
        "judge_challenge": "Challenge for {name}: {text} Did {name} win?",
        "judge_challenge_vs": "Challenge for {name} against {opponent}: {text} Did {name} win?",
        "judge_won": "{name} won", "judge_lost": "{name} lost",
        "judge_dare": "Dare for {name}: {text} Did {name} do it?",
        "judge_did": "Did it", "judge_refused": "Refused / failed",
        "tries_challenge": "{name} tries to cheat fate with a challenge!",
        "tries_dare": "{name} tries to cheat fate with a dare!",
        "chose_challenge": "{name} chose a challenge.", "chose_dare": "{name} chose a dare.",
        "last_standing": "With no one left to finish the job, {name} crawls out of it alive.",
        "cause_wounds": "Died of wounds ({cause})",
        "everyone_drinks": "Everyone drinks {drink}: {reason}.",
        "drinks": "{name} drinks {drink}{water}: {reason}.{notes}",
        "non_alcoholic": " (non-alcoholic)",
        "note_shot_limit": "shot limit reached, sips instead",
        "note_sip_limit": "drink limit reached, water instead",
        # built-in Gamemaker
        "roll_dc": " ({stat} roll {total}, needed {dc})",
        "roll_vs": " ({stat}: {name} {mine} vs {other} {theirs})",
        "other_gone": "By the time {name} acts, {other} is already gone.",
        "someone": "someone",
        "escape_1": "{name} escapes by a hair.", "escape_2": "At the last second, {name} slips away.",
        "escape_3": "{name} cheats death. The Capitol groans.", "escape_4": "Somehow, {name} walks out of it alive.",
        "no_events": "No events are enabled for this language. Turn some on in the Events tab.",
        "template_gone": "This event was changed or deleted while the game was running.",
        # classic events
        "corn.prompt": "The gong sounds. {name}, the Cornucopia is piled with weapons and supplies, but the others are already sprinting toward it. What do you do?",
        "corn.run": "Sprint into the Cornucopia for weapons", "corn.grab": "Grab a backpack near your plate, then run",
        "corn.flee": "Run straight for cover",
        "corn.run_ok": "{name} reaches the Cornucopia first and escapes with a {weapon} and a {supply}.",
        "corn.run_dead": "{name} is caught in the bloodbath at the Cornucopia.",
        "corn.run_hurt": "{name} is wounded in the chaos and escapes empty-handed.",
        "corn.cause": "Killed in the bloodbath at the Cornucopia",
        "corn.grab_ok": "{name} snatches a backpack with a {supply} inside and disappears into cover.",
        "corn.grab_fail": "{name} grabs at a backpack, takes a hit, and runs off with nothing.",
        "corn.grab_cause": "Killed near the Cornucopia",
        "corn.flee_stream": "{name} runs from the Cornucopia and finds a quiet stream.",
        "corn.flee_hide": "{name} runs from the Cornucopia and hides.",
        "ally.armed": ", a {weapon} in hand",
        "ally.prompt": "{name}, {other} approaches you{armed}. \"We'd last longer together,\" they say. Will you team up?",
        "ally.accept": "Team up with {other}", "ally.decline": "Refuse and go your own way",
        "ally.ambush": "Pretend to agree, then attack {other}",
        "ally.gone": "By the time {name} decides, the other tribute is gone.",
        "ally.formed": "{name} and {other} shake hands and form an alliance.",
        "ally.ambushed": "{name} fakes a smile and strikes. ",
        "ally.declined": "{name} turns {other} down. They part ways warily.",
        "enc.armed": " They're carrying a {weapon}.",
        "enc.betrayal": "{name}, only your alliance is left. {other} is asleep a few steps away.{armed} There can only be one victor.",
        "enc.prompt": "{name}, you stumble upon {other} by a fallen tree. They haven't seen you yet.{armed}",
        "enc.attack": "Attack {other}", "enc.sneak": "Slip away quietly", "enc.truce": "Step out and propose a truce",
        "enc.gone": "{name} looks again, but the other tribute is gone.",
        "enc.attacks": "{name} attacks first. ",
        "enc.slipped": "{name} slips away before {other} notices.",
        "enc.spotted": "A branch snaps. {other} spots {name}. ",
        "enc.truced": "{name} talks {other} down. They agree to leave each other alone, for now.",
        "enc.distrust": "{other} doesn't trust {name}. ",
        "thirst.prompt": "{name}, your lips are cracked and your head is pounding. You need water.{hint}",
        "thirst.hint": " You can hear a river nearby.",
        "thirst.bottle": "Drink from your water bottle", "thirst.river": "Drink straight from the river",
        "thirst.purify": "Purify river water with iodine first", "thirst.search": "Keep searching for a cleaner source",
        "thirst.drank_bottle": "{name} drains the water bottle.",
        "thirst.purified": "{name} purifies the river water and drinks safely.",
        "thirst.clean": "{name} drinks from the river. The water is clean.",
        "thirst.cramps": "{name} drinks from the river and gets stomach cramps, but recovers.",
        "thirst.cause_cramps": "Died from contaminated water",
        "thirst.poisoned": "{name} drinks from the river. The water was poisoned.",
        "thirst.cause_poison": "Poisoned by contaminated river water",
        "thirst.sick": "{name} drinks from the river and gets violently sick.",
        "thirst.spring": "{name} follows the moss and finds a clean spring.",
        "thirst.none": "{name} searches for hours and finds no water.",
        "hunger.prompt": "{name}, your stomach is cramping from hunger.",
        "hunger.pack": "Eat your food pack", "hunger.berries": "Eat the unfamiliar dark berries growing nearby",
        "hunger.hunt": "Go hunting", "hunger.forage": "Forage for roots and plants",
        "hunger.ate_pack": "{name} eats the food pack.",
        "hunger.safe_berries": "{name} picks only the safe berries and eats well.",
        "hunger.cause_berries": "Ate poisonous berries",
        "hunger.poison_dead": "{name} eats the berries. They were poisonous.",
        "hunger.poison_sick": "{name} eats the berries and spends the day vomiting.",
        "hunger.lucky": "{name} eats the berries. Luckily, they were safe.",
        "hunger.hunted": "{name} hunts down a rabbit and eats well.",
        "hunger.hunt_fail": "{name} wastes hours hunting and catches nothing.",
        "hunger.roots": "{name} digs up some edible roots.",
        "hunger.nothing": "{name} forages and finds nothing.",
        "amb.roots": "{name} finds some edible roots.", "amb.no_food": "{name} looks for food but finds nothing.",
        "amb.found": "{name} finds a {item} in an abandoned camp.",
        "amb.cause_cold": "Froze to death in the night",
        "amb.shiver": "{name} shivers through the night without shelter.",
        "amb.sleeps": "{name} sleeps {spot}.",
        "amb.first_aid": "{name} patches up their wounds with a first aid kit.",
        "amb.wander_1": "{name} climbs a ridge to scout the arena.",
        "amb.wander_2": "{name} sharpens a stick into a crude spear.",
        "amb.wander_3": "{name} watches the sky and thinks of home.",
        "amb.wander_4": "{name} covers their tracks with branches.",
        "amb.wander_5": "{name} practises with what little they have.",
    },
    "uk": {
        "games_begin": "Ігри починаються. Арена: {arena}. На арену піднімаються {count}.",
        "phase_header": "--- {phase} {day} ---",
        "phase.day": "День", "phase.night": "Ніч",
        "cannon": "Лунає гарматний постріл. Загибель: {name} ({cause}).",
        "victory": "{name} перемагає в Іграх!",
        "no_victor": "Не вижив ніхто. Капітолій незадоволений.",
        "finale": "Розпорядникам набридло чекати. Арена стискається.",
        "finale_cause": "Фінал Розпорядників",
        "hazard_escape": "{name} уникає небезпеки: {hazard}.",
        "hazard_hurt": "{name} отримує важкі поранення. Причина: {hazard}.",
        "cause_dehydration": "Смерть від зневоднення",
        "cause_starved": "Смерть від голоду",
        "fight_with": ", зброя: {weapon}", "fight_bare": ", голими руками",
        "fight_win": "{winner} бере гору. Переможено: {loser}{how}.",
        "fight_wound": "{winner} ранить суперника{how}. {loser} тікає, стікаючи кров'ю.",
        "cause_killed_by": "Вбивця — {winner}{how}",
        "cause_wounds_after_fight": "Смерть від ран після бійки (суперник — {loser})",
        "lies_low": "{name} ховається й чекає, поки мине {phase}.",
        "esc_accept": "Прийняти долю і випити {drink}", "esc_accept_free": "Прийняти долю",
        "esc_pay": "Заплатити {drink}, щоб урятуватися",
        "esc_challenge": "Виклик: {text}", "esc_challenge_vs": "Виклик (суперник — {opponent}): {text}",
        "esc_dare": "Дія: {text}",
        "esc_prompt": "{fate} Що робитиме {name}?",
        "danger_death": "{name} у смертельній небезпеці…", "danger_injury": "{name} от-от отримає поранення…",
        "reason_accepted": "прийнята доля: {cause}", "reason_paid": "викуп від долі",
        "reason_failed_challenge": "програний виклик", "reason_failed_dare": "відмова від дії",
        "reason_gamemaker": "так вирішив Розпорядник",
        "judge_challenge": "Виклик для гравця {name}: {text} Хто виграв?",
        "judge_challenge_vs": "Виклик для гравця {name} (суперник — {opponent}): {text} Хто виграв?",
        "judge_won": "Перемога: {name}", "judge_lost": "Поразка: {name}",
        "judge_dare": "Дія для гравця {name}: {text} Виконано?",
        "judge_did": "Виконано", "judge_refused": "Відмова / не вийшло",
        "tries_challenge": "{name} кидає виклик долі!",
        "tries_dare": "{name} береться за дію, щоб обдурити долю!",
        "chose_challenge": "Вибір: виклик ({name}).", "chose_dare": "Вибір: дія ({name}).",
        "last_standing": "Добити вже нікому — {name} виживає.",
        "cause_wounds": "Смерть від ран ({cause})",
        "everyone_drinks": "Всі п'ють {drink}: {reason}.",
        "drinks": "{name} п'є {drink}{water}: {reason}.{notes}",
        "non_alcoholic": " (безалкогольне)",
        "note_shot_limit": "ліміт шотів вичерпано, замість них ковтки",
        "note_sip_limit": "ліміт випитого вичерпано, далі вода",
        "roll_dc": " ({stat}: кидок {total}, треба {dc})",
        "roll_vs": " ({stat}: {name} — {mine}, {other} — {theirs})",
        "other_gone": "Поки {name} вирішує, {other} зникає з поля зору.",
        "someone": "хтось",
        "escape_1": "{name} вислизає на волосину від смерті.", "escape_2": "В останню мить {name} вислизає.",
        "escape_3": "{name} обдурює смерть. Капітолій розчарований.", "escape_4": "Якимось дивом {name} виживає.",
        "no_events": "Для цієї мови не увімкнено жодної події. Увімкніть їх на вкладці «Події».",
        "template_gone": "Цю подію змінили або видалили під час гри.",
        "corn.prompt": "Лунає гонг. {name}, Ріг достатку завалений зброєю та припасами, але інші вже біжать до нього. Що робиш?",
        "corn.run": "Бігти до Рогу по зброю", "corn.grab": "Схопити рюкзак біля своєї платформи й тікати",
        "corn.flee": "Одразу бігти в укриття",
        "corn.run_ok": "{name} добігає до Рогу раніше за всіх і тікає зі здобиччю: {weapon} і {supply}.",
        "corn.run_dead": "{name} гине в різанині біля Рогу достатку.",
        "corn.run_hurt": "У хаосі {name} отримує рану й тікає з порожніми руками.",
        "corn.cause": "Різанина біля Рогу достатку",
        "corn.grab_ok": "{name} хапає рюкзак (всередині: {supply}) і зникає в укритті.",
        "corn.grab_fail": "{name} тягнеться до рюкзака, отримує удар і тікає ні з чим.",
        "corn.grab_cause": "Смерть біля Рогу достатку",
        "corn.flee_stream": "{name} тікає від Рогу й знаходить тихий струмок.",
        "corn.flee_hide": "{name} тікає від Рогу й ховається.",
        "ally.armed": ", у руках: {weapon}",
        "ally.prompt": "{name}, до тебе підходить {other}{armed}. «Разом ми протримаємося довше». Об'єднаєтеся?",
        "ally.accept": "Об'єднатися ({other})", "ally.decline": "Відмовитися й піти своїм шляхом",
        "ally.ambush": "Удати згоду, а потім напасти ({other})",
        "ally.gone": "Поки {name} вирішує, інший трибут зникає.",
        "ally.formed": "{name} і {other} тиснуть руки й укладають союз.",
        "ally.ambushed": "{name} фальшиво посміхається й б'є. ",
        "ally.declined": "{name} відмовляє. {other} обережно йде геть.",
        "enc.armed": " У руках: {weapon}.",
        "enc.betrayal": "{name}, від вашого союзу більше нікого не лишилося. {other} спить за кілька кроків.{armed} Переможець може бути лише один.",
        "enc.prompt": "{name}, біля поваленого дерева ти натрапляєш на іншого трибута: {other}. Тебе ще не помітили.{armed}",
        "enc.attack": "Напасти ({other})", "enc.sneak": "Тихо вислизнути", "enc.truce": "Вийти й запропонувати перемир'я",
        "enc.gone": "{name} озирається, але іншого трибута вже немає.",
        "enc.attacks": "{name} нападає першим ударом. ",
        "enc.slipped": "{name} вислизає, і {other} нічого не помічає.",
        "enc.spotted": "Тріщить гілка. {other} помічає, що поруч {name}. ",
        "enc.truced": "{name} умовляє не битися, і {other} погоджується. Поки що вони не чіпатимуть одне одного.",
        "enc.distrust": "{other} не вірить жодному слову. {name} мусить битися. ",
        "thirst.prompt": "{name}, губи потріскалися, голова розколюється. Тобі потрібна вода.{hint}",
        "thirst.hint": " Неподалік чути річку.",
        "thirst.bottle": "Випити з пляшки", "thirst.river": "Пити просто з річки",
        "thirst.purify": "Спершу знезаразити воду йодом", "thirst.search": "Шукати чистіше джерело",
        "thirst.drank_bottle": "{name} випиває всю пляшку.",
        "thirst.purified": "{name} знезаражує річкову воду й безпечно п'є.",
        "thirst.clean": "{name} п'є з річки. Вода чиста.",
        "thirst.cramps": "{name} п'є з річки, і шлунок зводить судомою, але минає.",
        "thirst.cause_cramps": "Смерть від брудної води",
        "thirst.poisoned": "{name} п'є з річки. Вода була отруєна.",
        "thirst.cause_poison": "Отруєння річковою водою",
        "thirst.sick": "{name} п'є з річки, і починається жахливе блювання.",
        "thirst.spring": "{name} йде за мохом і знаходить чисте джерело.",
        "thirst.none": "{name} годинами шукає воду, але марно.",
        "hunger.prompt": "{name}, шлунок зводить від голоду.",
        "hunger.pack": "З'їсти свій пайок", "hunger.berries": "З'їсти незнайомі темні ягоди, що ростуть поруч",
        "hunger.hunt": "Піти на полювання", "hunger.forage": "Шукати коріння й рослини",
        "hunger.ate_pack": "{name} з'їдає пайок.",
        "hunger.safe_berries": "{name} вибирає лише безпечні ягоди й наїдається.",
        "hunger.cause_berries": "Отруйні ягоди",
        "hunger.poison_dead": "{name} їсть ягоди. Вони отруйні.",
        "hunger.poison_sick": "{name} їсть ягоди й увесь день блює.",
        "hunger.lucky": "{name} їсть ягоди. На щастя, вони безпечні.",
        "hunger.hunted": "{name} вполює кролика й добре наїдається.",
        "hunger.hunt_fail": "{name} годинами полює, але нічого не вполює.",
        "hunger.roots": "{name} викопує їстівне коріння.",
        "hunger.nothing": "{name} шукає їжу, але нічого не знаходить.",
        "amb.roots": "{name} знаходить їстівне коріння.", "amb.no_food": "{name} шукає їжу, але марно.",
        "amb.found": "{name} знаходить у покинутому таборі: {item}.",
        "amb.cause_cold": "Замерзає вночі",
        "amb.shiver": "{name} тремтить усю ніч без укриття.",
        "amb.sleeps": "{name} спить {spot}.",
        "amb.first_aid": "{name} перев'язує рани аптечкою.",
        "amb.wander_1": "{name} вилазить на пагорб, щоб оглянути арену.",
        "amb.wander_2": "{name} загострює палицю на грубий спис.",
        "amb.wander_3": "{name} дивиться в небо й думає про дім.",
        "amb.wander_4": "{name} замітає сліди гілками.",
        "amb.wander_5": "{name} тренується з тим, що є під рукою.",
    },
}


def t(locale: str, key: str, /, **kw) -> str:
    template = MESSAGES.get(locale, {}).get(key) or MESSAGES["en"][key]
    return fmt(template, **kw)
