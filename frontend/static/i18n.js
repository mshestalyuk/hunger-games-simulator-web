// Interface language: Ukrainian by default, English as the alternative.
// Game texts (feed, duel results, content) come from the server in each game's own language.

const I18N = (() => {
  const DICT = {
    en: {
      "title": "Hunger Games Simulator", "lang.switch": "УКР", "lang.switch_title": "Українською",
      "nav.tributes": "Tributes", "nav.arenas": "Arenas", "nav.events": "Duels", "nav.new_game": "New game", "nav.games": "Games",
      "sound.on": "Sound on", "sound.off": "Sound off",
      // tributes
      "trib.add_title": "Reap a tribute", "trib.list_title": "The tributes",
      "f.name": "Name", "f.age": "Age", "f.gender": "Gender", "f.height": "Height (cm)", "f.bio": "Bio", "f.photo": "Photo",
      "f.bio_placeholder": "Grew up in a village, hunts with a bow, very quiet. Can't swim.",
      "trib.hint_ai": "{reader} reads this to set stats and skills. Strengths, weaknesses, quirks, everything counts. The bio is also read out in the parade.",
      "trib.hint_keywords": "Keyword rules (English or Ukrainian) read this to set stats and skills. Strengths, weaknesses, quirks, everything counts. The bio is also read out in the parade.",
      "trib.add": "Add tribute", "trib.preview": "Preview stats", "trib.none": "No tributes yet. Write a bio above to add the first one.",
      "trib.bio_first": "Write a bio first",
      "trib.clear": "Delete all tributes",
      "trib.confirm_one": "{name} took part in {games}. Delete the tribute and those games?",
      "trib.confirm_all": "Delete all {n}?", "trib.confirm_all_games": "Delete all {n}? All games ({games}) will be deleted too.",
      "bulk.title": "Add several at once", "bulk.add": "Add them",
      "bulk.hint": "One tribute per block, blocks separated by an empty line. First line: the name, then age and height if you like. The lines below it are the bio.",
      "bulk.placeholder": "Olya, 27, 165\nA quiet archer from the Carpathians, reads tracks like a book.\n\nTaras, 35\nFormer boxer, strong and hot-tempered. Can't swim.",
      "bulk.preview": "Ready to add {n}: {names}.", "bulk.no_bio": "{name} has no bio yet: add a line under the name.",
      "bulk.added": "Added {n}.",
      "games.clear": "Delete all games", "games.delete": "Delete game",
      "games.confirm_one": "Delete the game \u201c{name}\u201d with its whole feed?", "games.confirm_all": "Delete all {n}? Tributes stay.",
      "th.name": "Name", "th.age": "Age", "th.height": "Height", "th.bio": "Bio", "th.skills_why": "Skills / why", "th.skills": "skills",
      "trib.no_skills": "no skills", "trib.read_by": "read by {who}", "btn.regenerate": "Regenerate", "btn.delete": "Delete",
      "btn.edit": "Edit", "btn.save": "Save", "btn.cancel": "Cancel", "trib.new_photo": "New photo (optional)",
      "trib.edit_hint": "Saving recalculates stats and skills from the new bio, age and height.",
      "reader.claude": "Claude", "reader.gemini": "Gemini", "reader.keywords": "keyword rules", "reader.hand": "hand",
      // arenas
      "arenas.title": "Arenas", "th.arena": "Name", "th.terrain": "Terrain", "th.climate": "Climate", "th.water": "Water",
      "th.water_safety": "Water safety", "th.food": "Food", "th.hazard_freq": "Hazard freq.", "th.hazards": "Hazards",
      "th.features": "Features",
      // content tab
      "c.title": "Duels, stakes and arena events",
      "c.hint": "Everything that happens at a party game comes from here. Switch off what doesn't suit your crowd and add your own mini-games and events.",
      "c.lang": "Content language",
      "c.room_title": "Mini-games for the room", "c.room_hint": "Real contests; the room says who won.",
      "c.dice_title": "Dice duels", "c.dice_hint": "The arena rolls: d20 + a stat + 3 for each matching skill, for both tributes.",
      "c.rules_title": "Stakes", "c.rules_hint": "One is drawn before every duel: what the loser drinks (and sometimes everyone else).",
      "c.events_title": "Arena events", "c.events_hint": "They happen at dawn, between duels and at night.",
      "c.add_room": "Add a mini-game", "c.add_event": "Add an event", "c.add": "Add",
      "c.on_count": "{on} of {total} on", "c.yours": "yours", "c.on": "on", "c.from_day": "from day {n}",
      "c.stat": "{stat}", "c.both_sips": "both drink {drink} while playing",
      "f.title": "Title", "f.rules": "Rules", "f.category": "Kind", "f.both_sips": "Sips both players drink while playing",
      "f.text": "Text", "f.target": "Who it's for", "f.sips": "Sips",
      "f.rules_placeholder": "Whoever can say \"Your Excellency\" to Misha longer without laughing.",
      "f.event_placeholder": "Everyone who has ever been late to this party drinks.",
      "cat.physical": "Physical", "cat.mind": "Quick thinking", "cat.social": "The room votes", "cat.luck": "Luck",
      "cat.drinking": "With drinks", "cat.talent": "Knack",
      "target.none": "No one in particular: a rule or a game for the room", "target.alive": "All the living drink",
      "target.all": "Everyone drinks, the fallen too", "target.random": "A random tribute ({name} in the text)",
      "target.tallest": "The tallest ({name})", "target.youngest": "The youngest ({name})", "target.oldest": "The oldest ({name})",
      "target.lowest_hp": "The weakest ({name})", "target.last_loser": "The last duel's loser ({name})",
      "target.fallen": "The fallen", "target.highest_hp": "The healthiest ({name})", "target.most_wins": "The crowd favourite ({name})",
      "target.last_winner": "The last duel's winner ({name})", "target.drunkest": "Who drank most ({name})",
      "target.soberest": "The soberest ({name})", "target.shortest": "The shortest ({name})",
      "sum.loser": "loser: {drink}", "sum.winner": "winner: {drink}", "sum.others": "everyone else: {drink}",
      "sum.give": "winner hands out {sips}", "sum.hp": "{hp} HP", "sum.drink": "{drink}",
      "phase.day": "by day", "phase.night": "at night", "phase.any": "any time",
      // new game
      "ng.title": "Start the Games", "ng.default_name": "The Games", "ng.arena": "Arena", "ng.mode": "Mode",
      "ng.mode_classic": "Classic: a story with choices, works offline",
      "ng.mode_party": "Party: drinking duels between real players",
      "ng.locale": "Game language", "ng.party_rules": "Party rules",
      "ng.pace": "Length", "pace.short": "Short: duels hit harder", "pace.normal": "Normal", "pace.long": "Long: more duels",
      "ng.estimate": "About {duels} for {n} players, one at a time.",
      "ng.max_shots": "Max shots per player",
      "ng.max_sips": "Max sips per player, then water", "ng.adults": "All players are of legal drinking age",
      "ng.seed": "Seed (optional)", "ng.start": "Start the Games",
      "ng.help_classic": "Pick 2–12 tributes. Tick \"you decide\" for the ones whose choices you'll make; the rest are bots.",
      "ng.help_party": "Pick 2–12 players. Everyone plays themselves; tick \"sober\" for anyone who isn't drinking.",
      "th.enter": "Enter", "th.tribute": "Tribute", "th.you_decide": "You decide", "th.sober": "Sober",
      "ng.sober_title": "Drinks become non-alcoholic", "ng.selected": "{n}/{max} selected",
      // games
      "games.title": "Games", "games.none": "No games yet. Start one from \"New game\".", "games.finished": "finished",
      "games.day": "day {n}", "games.party": ", party",
      "g.mode_party": "Party mode.", "g.mode_classic": "Classic mode.", "g.waiting_start": "The tributes wait on their plates.",
      "g.day": "Day {day}.", "g.night": "Night {day}.", "g.alive": "{alive} of {total} alive.",
      "g.limits": " Limits: {shots} and {sips} each.",
      "g.over": "The Games are over", "g.advance": "Advance to the next phase", "g.begin": "Begin the Games",
      "g.all_answered": "Everyone has answered. Advance when you're ready.",
      "g.sober": "sober", "g.victor": "Victor", "g.no_fallen": "No one has fallen yet.", "g.fallen_label": "The fallen",
      "g.tributes": "Tributes", "g.feed": "Arena feed", "g.parade": "Parade of tributes",
      "v.victor_of": "Victor of {game}", "v.with_kills": ", with {kills}", "v.none": "No victor", "v.none_text": "The arena took everyone.",
      "v.tab": "The final tab", "th.player": "Player", "th.shots": "Shots", "th.sips": "Sips", "th.place": "Placement",
      "th.record": "Duels",
      // the party stage
      "st.start_title": "The tributes are on their plates",
      "st.start_text": "Before the first gong, meet the tributes: the parade shows each one and reads their bio out loud.",
      "st.parade": "Start the parade", "st.skip_parade": "Begin without the parade",
      "st.next": "Next", "st.day": "Day {day}", "st.day_text": "Every tribute fights a duel today. The loser loses {hp} HP and drinks.",
      "st.night": "Night {day}", "st.vs": "vs", "st.stake": "The stake",
      "st.finale": "The final duel: the loser dies",
      "st.hp": "−{hp} HP", "st.loser_drinks": "the loser drinks {drink}",
      "st.winner_drinks": "the winner drinks {drink}", "st.others_drink": "everyone else drinks {drink}",
      "st.give": "the winner hands out {sips}", "st.both_sips": "Both drink {drink} while playing.",
      "st.who_won": "Who won?", "st.roll": "The arena rolls for {stat}. Skills that add +3: {skills}.",
      "st.no_skills": "none", "st.swap": "Another game", "st.swaps_left": "Another game ({n} left)",
      "st.keys": "Keys: 1 or 2 picks the winner, R rolls, Space goes on.",
      "st.wins": "Wins", "st.dies": "Falls", "st.crit": "Natural 20: critical hit!",
      "st.roll_line": "d20 {die} + {stat} {sv}{skill}",
      "st.roll_skill": " + skills {skill}",
      "st.fallen_today": "Fallen today", "st.event": "Arena event",
      "st.kind_dice": "The arena rolls the dice", "st.kind_room": "{cat}",
      "card.physical": "A physical mini-game", "card.mind": "A quick-thinking mini-game", "card.social": "The room votes",
      "card.luck": "A game of luck", "card.drinking": "A drinking mini-game", "card.talent": "A game of knack",
      // the parade
      "pa.counter": "Tribute {i} of {n}", "pa.height": "{h} cm",
      "pa.next": "Next", "pa.prev": "Back", "pa.skip": "Skip the parade", "pa.begin": "Let the Games begin!",
      "pa.close": "Close", "pa.voice_on": "Voice on", "pa.voice_off": "Voice off",
      "pa.no_voice": "This browser has no English voice, so the bio is shown as text only.",
      "pa.say": "Tribute {i}. {name}. {facts}. {bio}", "pa.say_age": "{age} old", "pa.say_height": "{h} tall",
      "pa.stats": "Stats", "pa.skills": "Skills",
    },
    uk: {
      "title": "Симулятор Голодних ігор", "lang.switch": "EN", "lang.switch_title": "English",
      "nav.tributes": "Трибути", "nav.arenas": "Арени", "nav.events": "Дуелі", "nav.new_game": "Нова гра", "nav.games": "Ігри",
      "sound.on": "Звук увімк.", "sound.off": "Звук вимк.",
      "trib.add_title": "Новий трибут", "trib.list_title": "Трибути",
      "f.name": "Ім'я", "f.age": "Вік", "f.gender": "Стать", "f.height": "Зріст (см)", "f.bio": "Біографія", "f.photo": "Фото",
      "f.bio_placeholder": "Виросла в селі, полює з луком, дуже тиха. Не вміє плавати.",
      "trib.hint_ai": "{reader} читає біографію і визначає характеристики та навички. Важить усе: сильні сторони, слабкості, дивацтва. На параді трибутів біографію зачитують уголос.",
      "trib.hint_keywords": "Біографію розбирають правила за ключовими словами (українською чи англійською) і визначають характеристики та навички. Важить усе: сильні сторони, слабкості, дивацтва. На параді трибутів біографію зачитують уголос.",
      "trib.add": "Додати трибута", "trib.preview": "Переглянути характеристики",
      "trib.none": "Трибутів ще немає. Напишіть біографію вище, щоб додати першого.",
      "trib.bio_first": "Спершу напишіть біографію",
      "trib.clear": "Видалити всіх трибутів",
      "trib.confirm_one": "{name}: участь у {games}. Видалити трибута і пов'язані ігри?",
      "trib.confirm_all": "Видалити всіх ({n})?", "trib.confirm_all_games": "Видалити всіх ({n})? Усі ігри ({games}) теж буде видалено.",
      "bulk.title": "Додати кількох одразу", "bulk.add": "Додати",
      "bulk.hint": "Один трибут — один блок, блоки розділяйте порожнім рядком. Перший рядок: ім'я, за бажанням вік і зріст. Рядки під ним — біографія.",
      "bulk.placeholder": "Оля, 27, 165\nТиха лучниця з Карпат, читає сліди, як книжку.\n\nТарас, 35\nКолишній боксер, сильний і запальний. Не вміє плавати.",
      "bulk.preview": "Готово до додавання ({n}): {names}.", "bulk.no_bio": "{name}: ще немає біографії, додайте рядок під іменем.",
      "bulk.added": "Додано: {n}.",
      "games.clear": "Видалити всі ігри", "games.delete": "Видалити гру",
      "games.confirm_one": "Видалити гру «{name}» разом зі стрічкою?", "games.confirm_all": "Видалити всі ігри ({n})? Трибути залишаться.",
      "th.name": "Ім'я", "th.age": "Вік", "th.height": "Зріст", "th.bio": "Біографія", "th.skills_why": "Навички / чому",
      "th.skills": "навички",
      "trib.no_skills": "без навичок", "trib.read_by": "розібрано: {who}", "btn.regenerate": "Перерахувати", "btn.delete": "Видалити",
      "btn.edit": "Редагувати", "btn.save": "Зберегти", "btn.cancel": "Скасувати", "trib.new_photo": "Нове фото (необов'язково)",
      "trib.edit_hint": "Після збереження характеристики й навички перерахуються з нової біографії, віку та зросту.",
      "reader.claude": "Claude", "reader.gemini": "Gemini", "reader.keywords": "ключові слова", "reader.hand": "вручну",
      "arenas.title": "Арени", "th.arena": "Назва", "th.terrain": "Місцевість", "th.climate": "Клімат", "th.water": "Вода",
      "th.water_safety": "Чистота води", "th.food": "Їжа", "th.hazard_freq": "Частота небезпек", "th.hazards": "Небезпеки",
      "th.features": "Особливості",
      "c.title": "Дуелі, ставки й події арени",
      "c.hint": "Усе, що трапляється на вечірці, береться звідси. Вимкніть те, що не пасує вашій компанії, і додайте власні міні-ігри та події.",
      "c.lang": "Мова вмісту",
      "c.room_title": "Міні-ігри для кімнати", "c.room_hint": "Справжні змагання; переможця обирає кімната.",
      "c.dice_title": "Дуелі на кубиках", "c.dice_hint": "Арена кидає кубики: d20 + характеристика + 3 за кожну потрібну навичку, для обох трибутів.",
      "c.rules_title": "Ставки", "c.rules_hint": "Перед кожною дуеллю випадає одна ставка: що п'є той, хто програв (а часом і всі інші).",
      "c.events_title": "Події арени", "c.events_hint": "Трапляються на світанку, між дуелями та вночі.",
      "c.add_room": "Додати міні-гру", "c.add_event": "Додати подію", "c.add": "Додати",
      "c.on_count": "увімкнено {on} з {total}", "c.yours": "ваше", "c.on": "увімк.", "c.from_day": "від дня {n}",
      "c.stat": "{stat}", "c.both_sips": "під час гри обидва п'ють {drink}",
      "f.title": "Назва", "f.rules": "Правила", "f.category": "Тип", "f.both_sips": "Скільки ковтків обидва п'ють під час гри",
      "f.text": "Текст", "f.target": "Кого стосується", "f.sips": "Ковтки",
      "f.rules_placeholder": "Хто довше казатиме Міші «Ваша світлість», не засміявшись.",
      "f.event_placeholder": "Усі, хто хоч раз спізнювався на цю вечірку, п'ють.",
      "cat.physical": "Фізичні", "cat.mind": "На кмітливість", "cat.social": "Голосування кімнати", "cat.luck": "На удачу",
      "cat.drinking": "З алкоголем", "cat.talent": "На вправність",
      "target.none": "Нікого окремо: правило чи гра для кімнати", "target.alive": "Усі живі п'ють",
      "target.all": "Усі п'ють, і полеглі теж", "target.random": "Випадковий трибут ({name} у тексті)",
      "target.tallest": "Найвищий ({name})", "target.youngest": "Наймолодший ({name})", "target.oldest": "Найстарший ({name})",
      "target.lowest_hp": "Найслабший ({name})", "target.last_loser": "Хто програв останню дуель ({name})",
      "target.fallen": "Полеглі", "target.highest_hp": "Найздоровіший ({name})", "target.most_wins": "Улюбленець публіки ({name})",
      "target.last_winner": "Хто виграв останню дуель ({name})", "target.drunkest": "Хто випив найбільше ({name})",
      "target.soberest": "Найтверезіший ({name})", "target.shortest": "Найнижчий ({name})",
      "sum.loser": "програвший: {drink}", "sum.winner": "переможець: {drink}", "sum.others": "усі інші: {drink}",
      "sum.give": "переможець роздає {sips}", "sum.hp": "{hp} HP", "sum.drink": "{drink}",
      "phase.day": "удень", "phase.night": "уночі", "phase.any": "будь-коли",
      "ng.title": "Почати Ігри", "ng.default_name": "Ігри", "ng.arena": "Арена", "ng.mode": "Режим",
      "ng.mode_classic": "Класичний: історія з виборами, працює офлайн",
      "ng.mode_party": "Вечірка: дуелі з алкоголем між справжніми гравцями",
      "ng.locale": "Мова гри", "ng.party_rules": "Правила вечірки",
      "ng.pace": "Тривалість", "pace.short": "Коротка: дуелі б'ють сильніше", "pace.normal": "Звичайна", "pace.long": "Довга: більше дуелей",
      "ng.estimate": "Приблизно {duels} на {n} гравців, по одній.",
      "ng.max_shots": "Максимум шотів на гравця",
      "ng.max_sips": "Максимум ковтків на гравця, далі вода", "ng.adults": "Усім гравцям уже можна вживати алкоголь",
      "ng.seed": "Сід (необов'язково)", "ng.start": "Почати Ігри",
      "ng.help_classic": "Оберіть 2–12 трибутів. Позначте «Ви вирішуєте» для тих, за кого обиратимете самі; решта — боти.",
      "ng.help_party": "Оберіть 2–12 гравців. Кожен грає за себе; позначте «Без алкоголю» для тих, хто не п'є.",
      "th.enter": "Участь", "th.tribute": "Трибут", "th.you_decide": "Ви вирішуєте", "th.sober": "Без алкоголю",
      "ng.sober_title": "Напої стають безалкогольними", "ng.selected": "обрано {n}/{max}",
      "games.title": "Ігри", "games.none": "Ігор ще немає. Почніть нову на вкладці «Нова гра».", "games.finished": "завершено",
      "games.day": "день {n}", "games.party": ", вечірка",
      "g.mode_party": "Режим вечірки.", "g.mode_classic": "Класичний режим.", "g.waiting_start": "Трибути чекають на платформах.",
      "g.day": "День {day}.", "g.night": "Ніч {day}.", "g.alive": "Живих: {alive} з {total}.",
      "g.limits": " Ліміти: {shots} і {sips} на гравця.",
      "g.over": "Ігри завершено", "g.advance": "Наступна фаза", "g.begin": "Почати Ігри",
      "g.all_answered": "Усі відповіли. Переходьте далі, коли будете готові.",
      "g.sober": "без алкоголю", "g.victor": "Перемога", "g.no_fallen": "Ще ніхто не загинув.", "g.fallen_label": "Полеглі",
      "g.tributes": "Трибути", "g.feed": "Стрічка арени", "g.parade": "Парад трибутів",
      "v.victor_of": "Перемога в грі «{game}»", "v.with_kills": ", {kills}", "v.none": "Без переможця",
      "v.none_text": "Арена забрала всіх.",
      "v.tab": "Підсумковий рахунок", "th.player": "Гравець", "th.shots": "Шоти", "th.sips": "Ковтки", "th.place": "Місце",
      "th.record": "Дуелі",
      "st.start_title": "Трибути на платформах",
      "st.start_text": "Перед першим гонгом познайомтеся з трибутами: парад покаже кожного й зачитає біографію вголос.",
      "st.parade": "Почати парад", "st.skip_parade": "Почати без параду",
      "st.next": "Далі", "st.day": "День {day}", "st.day_text": "Сьогодні кожен трибут вийде на дуель. Хто програє, втрачає {hp} HP і п'є.",
      "st.night": "Ніч {day}", "st.vs": "проти", "st.stake": "Ставка",
      "st.finale": "Фінальна дуель: програвший гине",
      "st.hp": "−{hp} HP", "st.loser_drinks": "програвший п'є {drink}",
      "st.winner_drinks": "переможець п'є {drink}", "st.others_drink": "усі інші п'ють {drink}",
      "st.give": "переможець роздає {sips}", "st.both_sips": "Під час гри обидва п'ють {drink}.",
      "st.who_won": "Хто переміг?", "st.roll": "Арена кидає кубики: {stat}. Навички, що дають +3: {skills}.",
      "st.no_skills": "немає", "st.swap": "Інша гра", "st.swaps_left": "Інша гра (лишилось: {n})",
      "st.keys": "Клавіші: 1 або 2 — переможець, R — кидок, пробіл — далі.",
      "st.wins": "Перемога", "st.dies": "Гине", "st.crit": "Природна двадцятка: критичний удар!",
      "st.roll_line": "d20 {die} + {stat} {sv}{skill}",
      "st.roll_skill": " + навички {skill}",
      "st.fallen_today": "Сьогодні полягли", "st.event": "Подія арени",
      "st.kind_dice": "Арена кидає кубики", "st.kind_room": "{cat}",
      "card.physical": "Фізична міні-гра", "card.mind": "Міні-гра на кмітливість", "card.social": "Голосування кімнати",
      "card.luck": "Гра на удачу", "card.drinking": "Міні-гра з алкоголем", "card.talent": "Гра на вправність",
      "pa.counter": "Трибут {i} з {n}", "pa.height": "{h} см",
      "pa.next": "Далі", "pa.prev": "Назад", "pa.skip": "Пропустити парад", "pa.begin": "Хай почнуться Ігри!",
      "pa.close": "Закрити", "pa.voice_on": "Голос увімк.", "pa.voice_off": "Голос вимк.",
      "pa.no_voice": "У цьому браузері немає українського голосу, тож біографію показано лише текстом.",
      "pa.say": "Трибут номер {i}. {name}. {facts}. {bio}", "pa.say_age": "{age}", "pa.say_height": "зріст {h}",
      "pa.stats": "Характеристики", "pa.skills": "Навички",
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
    [/^Tribute has taken part in/, "Цей трибут брав участь в іграх: видаліть його разом з ними."],
    [/^Built-in content can be switched off/, "Вбудований вміст можна вимкнути, але не видалити (після перезапуску він повернеться)."],
    [/^The game is over/, "Гру завершено."],
    [/still have to decide/, "Ще не всі трибути зробили вибір."],
    [/^Upload a JPEG/, "Завантажте зображення JPEG, PNG, WEBP або GIF."],
    [/^Max \d+ MB/, "Файл завеликий."],
    [/^Settle the duel first/, "Спершу визначте переможця дуелі."],
    [/^No more swaps/, "Цю дуель уже не можна замінити на іншу гру."],
    [/already exists/, "Такий запис уже існує."],
  ];

  let lang = "uk";
  try { lang = localStorage.getItem("hg-lang") || "uk"; } catch {}
  if (!DICT[lang]) lang = "uk";

  const fill = (s, vars) => s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
  const name = (group, key) => NAMES[lang]?.[group]?.[key] ?? String(key).replaceAll("_", " ");

  const UK_FORMS = {
    sip: ["ковток", "ковтки", "ковтків"], shot: ["шот", "шоти", "шотів"], kill: ["вбивство", "вбивства", "вбивств"],
    tribute: ["трибута", "трибутів", "трибутів"], game: ["гра", "ігри", "ігор"], gamein: ["грі", "іграх", "іграх"],
    win: ["перемога", "перемоги", "перемог"], loss: ["поразка", "поразки", "поразок"], duel: ["дуель", "дуелі", "дуелей"],
    year: ["рік", "роки", "років"], cm: ["сантиметр", "сантиметри", "сантиметрів"],
  };
  const EN_FORMS = { gamein: ["game", "games"], loss: ["loss", "losses"], year: ["year", "years"], cm: ["centimetre", "centimetres"] };

  function plural(n, unit) {
    if (lang === "uk") {
      const forms = UK_FORMS[unit];
      const i = n % 10 === 1 && n % 100 !== 11 ? 0 : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? 1 : 2;
      return `${n} ${forms[i]}`;
    }
    const [one, many] = EN_FORMS[unit] ?? [unit, `${unit}s`];
    return `${n} ${n === 1 ? one : many}`;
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
