# Hunger Games Simulator

A web-based Hunger Games simulator. You create up to 12 tributes by writing a short bio (plus optional photo, age and height). Their stats and skills are generated from the bio. Then you pick an arena and run the Games. There are two modes:

- **Party** (the main one): a light drinking game for adults, played on one shared screen. Every tribute is a real person in the room. It opens with a **parade of tributes** that shows each one and reads their bio out loud, then the arena calls **duels, one at a time**: a real mini-game the room judges, or a dice roll driven by the tributes' stats. The loser loses HP and drinks; at 0 HP they die. About two clicks per duel. Works fully offline, no API key.
- **Classic**: a story with choices, works offline. Tributes you control get decisions to make ("Maks, Misha wants to team up"); bots decide for themselves.

## Requirements

- Docker with the Compose plugin
- (local backend development only) [uv](https://docs.astral.sh/uv/) and Python 3.12+

## 1. Configure

```bash
cp .env.example .env   # optional, every value has a default
```

Everything works without any API key: bios are read by offline keyword rules (English and Ukrainian), and party games run on the built-in duel database. Optionally, add an AI key to `.env` so an AI reads bios instead (any language, more nuance):

| Provider | `.env` | Get a key | Default model |
|---|---|---|---|
| Claude | `ANTHROPIC_API_KEY` | platform.claude.com (billed separately from a claude.ai subscription) | `claude-haiku-5-5` (`PROFILER_MODEL`) |
| Gemini | `GEMINI_API_KEY` | aistudio.google.com/apikey (free tier available; on the free tier Google may use the content to improve its products) | `gemini-4-hydrogen` (`GEMINI_MODEL`) |

**Bio reader:** `PROFILER=auto` (Claude, else Gemini, else keyword rules), or force `claude`, `gemini` or `keywords`.

## 2. Run

```bash
docker compose up --build
```

- UI: http://localhost:8080
- API docs (Swagger): http://localhost:8000/docs
- Postgres: `localhost:5432` (user/pass/db from `.env`, default `hunger`/`hunger`/`hunger_games`)

On startup the backend runs `alembic upgrade head` and seeds 6 arenas and the duel database in both languages. Both steps are safe to repeat and never overwrite your changes.

For hot reload of backend code and frontend files:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

## 3. Develop the backend locally

```bash
cd backend
uv sync
uv run pytest                      # in-memory SQLite, no DB needed
TEST_DATABASE_URL=postgresql+psycopg://hunger:hunger@localhost:5432/hg_test uv run pytest   # against Postgres
```

After changing models:

```bash
uv run alembic revision --autogenerate -m "describe change"
uv run alembic upgrade head
```

---

## Project structure

```
hunger-games/
├── docker-compose.yml          # db (postgres:17) + backend (FastAPI) + frontend (nginx)
├── docker-compose.dev.yml      # hot-reload overrides
├── backend/
│   ├── Dockerfile, entrypoint.sh (migrate → seed → uvicorn)
│   ├── alembic/                # migrations
│   ├── app/
│   │   ├── main.py             # FastAPI app, /api routers, /uploads static
│   │   ├── models/             # Tribute, Arena, Game, Participant, GameEvent, Choice, Drink, DuelGame, DrinkRule, ArenaEvent
│   │   ├── schemas/            # Pydantic request/response models
│   │   ├── api/routes/         # tributes, arenas, games, content (duel games, drink rules, arena events)
│   │   ├── profiling/          # bio -> stats + skills (keyword rules, Claude or Gemini)
│   │   ├── engine/             # the simulation (no HTTP inside, easy to test / reuse)
│   │   │   ├── simulation.py   # classic game loop: advance(), resolve_choice()
│   │   │   ├── duel.py         # party mode: days, duels, results, arena events, nights, drink tab
│   │   │   ├── context.py      # per-turn toolbox: stat checks, damage, fights, logging
│   │   │   ├── events/         # one file per family of events
│   │   │   ├── hazards.py      # arena-wide disasters
│   │   │   ├── items.py        # weapons and supplies
│   │   │   └── policies.py     # how bots decide (ML hook)
│   │   └── seed/               # arenas.py, duels.py (built-in party content in Ukrainian and English)
│   └── tests/
└── frontend/static/            # plain HTML/CSS/JS behind nginx, no build step
    ├── app.js                  # UI logic: tabs, the party stage, the parade
    ├── i18n.js                 # interface texts, Ukrainian and English
    ├── sound.js                # arena sounds, synthesized in the browser (no audio files)
    └── fonts/                  # Forum + Fira Sans Condensed, bundled (SIL OFL), Latin + Cyrillic
```

## How the simulation works

- **Tribute** is a reusable character: name, bio, optional age (no limit), gender, height and photo. You never type stats: `app/profiling` turns the bio, age and height into six stats from 1 to 10 (strength, agility, intelligence, charisma, survival, stealth) and up to five skills from the fixed vocabulary in `engine/skills.py`. Each tribute also gets short notes explaining why. The profile is regenerated whenever the bio, age, height or gender change, or on `POST /api/tributes/{id}/regenerate`.
  - **Keyword profiler** (default, offline): regex rules in `profiling/keywords.py`, English and Ukrainian. Handles simple negation ("can't swim", "не вміє плавати"). Age adjusts stats (children are weak but sneaky, the elderly frail but wise). The same bio always gives the same result.
  - **Claude profiler** (when `ANTHROPIC_API_KEY` is set): reads bios in any language and returns structured output through a forced tool call. If a call fails, it falls back to the keyword profiler, so creating a tribute never breaks.
  - Height also matters in the engine: ≥185 cm gives +1 strength (reach), ≥190 cm gives −1 stealth, ≤160 cm gives +1 stealth.
- **Participant** is a tribute's state inside one game: health, hunger, thirst, inventory, alliance, kills, placement. It is `controller: human | bot`.
- **Arena specialities** drive the events: `water_availability`, `water_safety`, `food_availability`, `hazard_frequency`, `climate`, `hazards` and `features`. In Scorched Dunes most deaths are from dehydration. In Drowned City the canal water is usually poisoned.
- **Turn loop** (`POST /api/games/{id}/advance`):
  1. Hunger and thirst go up (faster in hot or dry arenas).
  2. A hazard may hit part of the field.
  3. Each living tribute gets one event, picked by weight. Events are either **auto** (forage, rest, find item) or **choice** (cornucopia, alliance offer, encounter, thirst, hunger).
  4. Bots resolve their choices immediately via the policy. Human choices stay pending, and the game status becomes `awaiting_choices`.
- **Answer a choice** with `POST /api/games/{id}/choices/{choice_id}` `{"option": "drink_river"}`. Once all choices are answered you can advance again.
- **Outcomes** are a d20 check: `d20 + stat + 3 per matching skill + bonus ≥ difficulty`.
- **Replayable**: each turn's RNG is seeded from `(game.seed, turn)`, so the same seed with the same decisions tells the same story.
- **Choice options depend on context**: you only see "drink from your water bottle" if you have one, "purify with iodine" only if you have iodine and the arena has a river, and "ambush" only if you're armed.

### Add a new event

```python
# backend/app/engine/events/needs.py (or a new file)
class Storm(ChoiceEvent):
    key = "storm_shelter"
    phases = ("night",)

    def weight(self, ctx, p):
        return 1.0 if "caves" in ctx.arena.features else 0.0

    def build(self, ctx, p):
        return ChoiceSpec(prompt=f"{ctx.n(p)}, a storm is coming...",
                          options=[Option("cave", "Hide in a cave"), Option("tree", "Climb a tree")])

    def resolve(self, ctx, p, option, context):
        ...
        return "narrative outcome"
```

Then add `Storm()` to `EVENTS` in `engine/events/__init__.py`. If bots should play it sensibly, add the option keys to `OPTION_STAT` in `policies.py`.

### Add an arena

Add it to `app/seed/arenas.py` (it's seeded on the next start), or `POST /api/arenas`. Hazard keys must exist in `engine/hazards.py` (`GET /api/arenas/hazards` lists them).

## Cleaning up and adding many tributes

- **Tributes tab → "Edit"** on any row: change the name, age, gender, height, bio or photo in place. Saving a new bio, age, height or gender recalculates stats and skills (also for a tribute in a running game: their stats change from the next duel on).
- **Tributes tab → "Add several at once"**: paste one tribute per block, blocks separated by an empty line. First line: the name, then age and height if you like (`Olya, 27, 165`); the lines below are the bio.
- **Delete a tribute who already played**: the app asks, then deletes the tribute together with the games they were in. **"Delete all tributes"** clears everything, games included. Your duel content and arenas stay.
- **Games tab**: "Delete game" in a game's header, "Delete all games" next to the list.

## Party mode: duels

Create a game with mode **Party**, tick "all players are of legal drinking age", and mark anyone who isn't drinking as **sober** (their drinks are logged as non-alcoholic). Put the browser on the TV: the stage card is built to be read from the sofa.

**The parade of tributes.** Right after you create the game, each tribute gets a full-screen card: portrait, age, height, stats, skills and bio. The browser reads the bio out loud with its own speech synthesis (nothing is sent anywhere) and moves on to the next tribute by itself. "Let the Games begin!" on the last card starts day 1. You can reopen the parade any time from the game header. Ukrainian voices: Chrome on Android, Edge on Windows ("Microsoft … Online" voices) and Safari on macOS/iOS have them; desktop Chrome on Windows usually doesn't, and then the parade shows the bio as text only.

**A day.** Every living tribute fights one duel (with an odd number, someone fights twice). Each press of **Next** moves one step:

1. **Dawn**: the day's damage, and sometimes an arena event or a hazard.
2. **Duel**: two tributes face off, with a game and **the stake** shown up front: the HP the loser loses and what they drink. Two kinds of duel:
   - **Room mini-games** (60%): arm wrestling, staring contests, capitals, rock-paper-scissors, a toast battle… The room plays it for real and taps the winner.
   - **Dice duels** (40%): the arena rolls `d20 + stat + 3 per matching skill` for both tributes, so the bios really matter. A natural 20 is a critical hit (+10 damage).
   - Props missing or nobody likes it? **Another game** swaps it (up to 3 times per duel).
3. **Result**: the winner, the dice, the drinks, the damage (the HP bar drains). At 0 HP the cannon fires.
4. Between duels, about one time in three: an **arena event** (a toast, a sponsor gift, a rule for the room).
5. **Night**: the faces of the day's fallen, a toast to them, sometimes a night event.

**Damage** grows each day: 25 HP on day 1, +10 a day, up to 65. **Length** (set per game) scales it: short ×1.4, normal ×1, long ×0.75. When two tributes are left, **the final duel is sudden death**. Only duels kill: arena events and hazards can hurt, never below 1 HP.

**Keys** for the host: `1` / `2` pick the winner, `R` rolls the dice, `Space` or `→` goes on. In the parade: `←` `→` and `Esc`.

**Limits** (set per game): `max_shots` per player (extra shots turn into 2 sips each) and `max_sips` per player (after that, every drink is water).

**Balance** (simulated over hundreds of games with random winners, normal length):

| Players | Duels | Presses of a button | Sips per player | Shots per player |
|---|---|---|---|---|
| 4 | ~9 | ~29 | ~8 | ~0.6 |
| 6 | ~15 | ~43 | ~10 | ~0.5 |
| 8 | ~20 | ~55 | ~11 | ~0.7 |
| 12 | ~31 | ~82 | ~14 | ~0.6 |

The New game page shows the estimate for your number of players. For 10–12 players, "short" keeps it to about an hour.

### The duel database

Everything in a party game comes from three tables you control in the **Duels** tab:

- **Duel games** (`duel_games`): 69 room mini-games in six kinds (physical, quick thinking, the room votes, luck, with drinks, knack) and 25 dice duels, some only for certain arenas.
- **Stakes** (`drink_rules`): 22, from "two sips" to "waterfall" and "a shot for two". Shots show up from day 2 on more often.
- **Arena events** (`arena_events`): 43: sponsor gifts, toasts, rules for the room ("no names until nightfall"), "never have I ever", events for the tallest, the youngest or the soberest, and arena-specific weather.

In the Duels tab you can switch any of them off and add your own mini-games and events (in-jokes about your friends work best). Everything else, and the full format, is in `backend/app/seed/duels.py`; the API takes the same format at `POST /api/content/duel-games`, `/drink-rules` and `/arena-events` (try it in Swagger at localhost:8000/docs). Everything is validated, so a typo can't break a game.

Built-in content is seeded on startup by key and language and never overwritten, so your switches and additions survive restarts. Built-in items can be switched off but not deleted. Each game uses the content in its own language, and falls back to English for a table where you switched all the Ukrainian rows off.

**Upgrading from the version with fates and AI Gamemakers:** migration `0007` closes any unfinished old-style party games (they can't continue as duels) and replaces the old event and task tables. Classic games and tributes are untouched.

## Languages: Ukrainian and English

- **Interface:** Ukrainian by default; the EN/УКР button in the header switches it, and each browser remembers its choice. All interface texts live in `frontend/static/i18n.js`.
- **Game texts:** every game has its own language (picked on the New game page, default = the interface language). The feed, duel results, drink lines, cannon lines and the victory are written in it, in both modes. Engine texts live in `backend/app/i18n.py`.
- **Built-in content:** every duel game, stake and arena event, the arena names and the hazards exist in both languages, side by side in `backend/app/seed/duels.py`. A test checks that every row has both, with the same placeholders.
- **Your own content:** the Duels tab has a content-language switch; what you add goes into the language selected there.
- **Bios:** the offline bio reader understands English and Ukrainian keywords, including negation ("не вміє плавати"), and writes its notes in the bio's language.
- **The parade** reads bios with a voice in the interface language, if the browser has one.

Ukrainian style used throughout: present tense, names always in their dictionary form ("Удар отримує {name}"), and no adjectives that agree with a name ("першим", "голодним"), because Ukrainian past tense and adjectives depend on gender and arbitrary names can't be declined automatically. Keep to that when you write your own Ukrainian content.

## Look and sound

The UI is an original take on a dystopian arena, not a copy of any film: no movie sounds, music, logos or quotes.

- **Type:** Forum (carved Roman capitals) for headings, Fira Sans Condensed for everything you interact with. Both are bundled, so the UI works offline, and both cover Cyrillic.
- **Colour means something:** bronze is the duel and the winner, red is damage, death and the final duel, green is the arena stepping in, night-blue is the toll of the day.
- **The cannon moment:** when a tribute dies, the screen darkens and shows their portrait and cause of death. Their face then joins the night-sky band of the fallen above the game. Click to skip one, or press Esc to skip them all.
- **Sounds** (`sound.js`) are generated live with the Web Audio API: a drum for each tribute in the parade, blades meeting when a duel is called, rattling dice, a body blow for lost HP, a cannon for each death, a gong at dawn, wind at nightfall, a chime for arena events, a glass clink for drinks, and a short fanfare for the victor. Toggle with the Sound button; the setting is remembered per browser.

## ML hook

`engine/policies.py` defines a `DecisionPolicy` protocol. `HeuristicPolicy` is the default. Write e.g. `ModelPolicy.choose(ctx, participant, choice) -> option_key` and return it from `get_policy()`.

The `choices` table already stores every decision (human and bot): event, prompt, options, context, chosen option, who decided, and the outcome. Together with participant state and the `game_events` log, that's your training dataset (`GET /api/games/{id}/choices`).

## API overview

| Method | Path | |
|---|---|---|
| GET/POST | `/api/tributes` | list / create: `{name, bio, age?, gender?, height_cm?}` |
| POST | `/api/tributes/profile-preview` | stats a bio would produce, nothing saved |
| POST | `/api/tributes/{id}/regenerate` | re-run profiling |
| POST | `/api/tributes/bulk` | `{tributes: [...]}`, up to 50 at once, all or nothing |
| DELETE | `/api/tributes?with_games=true` | delete every tribute (and, with the flag, every game) |
| GET/PATCH/DELETE | `/api/tributes/{id}` | DELETE needs `?with_games=true` if the tribute played: their games go too |
| POST | `/api/tributes/{id}/photo` | multipart `file` (jpeg/png/webp/gif, max 5 MB) |
| GET/POST | `/api/arenas` | |
| GET | `/api/arenas/hazards` | known hazard keys |
| GET/POST | `/api/games` | create: `{name, arena_id, mode, seed?, tributes: [{tribute_id, controller, sober}]}`, 2–12 tributes. All games take `locale` (`en`/`uk`). Party mode also takes `players_are_adults` (required), `pace` (`short`/`normal`/`long`), `max_shots`, `max_sips` |
| DELETE | `/api/games`, `/api/games/{id}` | delete all games / one game with its feed, choices and drinks; tributes and content stay |
| GET | `/api/games/{id}` | state, pending choices, and for party games `stage` (what the screen shows) and `plan` (day, wins and losses) |
| POST | `/api/games/{id}/advance` | classic: the next phase; party: the next step |
| POST | `/api/games/{id}/choices/{choice_id}` | `{option}`. Party duels: `a` / `b` (the winner), `roll` (dice), `swap` (another game) |
| GET | `/api/games/{id}/events?after_id=` | narrative log (poll with `after_id`) |
| GET | `/api/games/{id}/choices` | full decision history |
| GET | `/api/games/{id}/drinks` | the drinking tab (party mode) |
| GET | `/api/ai` | which reader turns bios into stats |
| GET/POST | `/api/content/duel-games?lang=` | duel games (POST validates the format) |
| GET/POST | `/api/content/drink-rules?lang=` | stakes |
| GET/POST | `/api/content/arena-events?lang=` | arena events |
| PATCH/DELETE | `/api/content/{table}/{id}` | `{enabled}` to switch on/off; delete only your own |

## Known limitations / next steps

- When a human tribute is the *target* of an alliance offer or encounter, the initiator decides. Only the initiator gets a prompt.
- No auth yet: anyone with the URL can play any game. Party mode is built for one shared screen run by a host.
- The AI bio readers have only been tested with scripted stand-ins, not real Claude or Gemini calls.
- The parade's voice depends on the browser and the OS (see Party mode). It was tested with a stand-in voice, not by ear.
- Room mini-games trust the room to say who won; ties are the room's business (play again).
- Stats live on the tribute, so editing a bio while that tribute is in a running game changes them mid-game. Snapshot stats into `participants` when a game starts if that matters.
- Tributes created before migration `0002` keep their hand-entered stats (shown as "manual") until you click Regenerate.
- Photos live on a Docker volume (`uploads`). Move them to S3/MinIO before deploying anywhere real.
