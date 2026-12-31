# Hunger Games Simulator

A web-based Hunger Games simulator. You create up to 12 tributes by writing a short bio (plus optional photo, age and height). Their stats and skills are generated from the bio. Then you pick an arena and run the Games turn by turn (day, night, day...). There are two modes:

- **Classic**: built-in events, works offline. Tributes you control get decisions to make ("Maks, Misha wants to team up"); bots decide for themselves.
- **Party**: a drinking game for adults. Claude is the Gamemaker: it writes every event from the players' bios and decides every outcome. Each tribute is a real person in the room. Deaths and injuries can be escaped by drinking more, winning a real-world challenge, or doing a dare.

## Requirements

- Docker with the Compose plugin
- (local backend development only) [uv](https://docs.astral.sh/uv/) and Python 3.12+

## 1. Configure

```bash
cp .env.example .env   # optional, every value has a default
```

Set `ANTHROPIC_API_KEY` in `.env` (create one at console.anthropic.com; API usage is billed separately from a claude.ai subscription) to:

- generate stats from bios with Claude (any language, including Ukrainian and Polish) instead of offline English keyword rules
- enable **party mode** (the AI Gamemaker)

## 2. Run

```bash
docker compose up --build
```

- UI: http://localhost:8080
- API docs (Swagger): http://localhost:8000/docs
- Postgres: `localhost:5432` (user/pass/db from `.env`, default `hunger`/`hunger`/`hunger_games`)

On startup the backend runs `alembic upgrade head` and seeds 6 arenas. Both steps are safe to repeat.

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
│   │   ├── models/             # Tribute, Arena, Game, Participant, GameEvent, Choice, Drink
│   │   ├── schemas/            # Pydantic request/response models
│   │   ├── api/routes/         # tributes, arenas, games
│   │   ├── director/           # party mode AI Gamemaker: prompts, output schemas, Claude client
│   │   ├── profiling/          # bio -> stats + skills (keyword rules or Claude)
│   │   ├── engine/             # the simulation (no HTTP inside, easy to test / reuse)
│   │   │   ├── simulation.py   # classic game loop: advance(), resolve_choice()
│   │   │   ├── party.py        # party mode loop: AI events, fates, escapes, drink tab
│   │   │   ├── context.py      # per-turn toolbox: stat checks, damage, fights, logging
│   │   │   ├── events/         # one file per family of events
│   │   │   ├── hazards.py      # arena-wide disasters
│   │   │   ├── items.py        # weapons and supplies
│   │   │   └── policies.py     # how bots decide (ML hook)
│   │   └── seed/arenas.py      # arena "database"
│   └── tests/
└── frontend/static/            # plain HTML/CSS/JS behind nginx, no build step
    ├── app.js                  # UI logic
    ├── sound.js                # arena sounds, synthesized in the browser (no audio files)
    └── fonts/                  # Forum + Fira Sans Condensed, bundled (SIL OFL), Latin + Cyrillic
```

## How the simulation works

- **Tribute** is a reusable character: name, bio, optional age (no limit), gender, height and photo. You never type stats: `app/profiling` turns the bio, age and height into six stats from 1 to 10 (strength, agility, intelligence, charisma, survival, stealth) and up to five skills from the fixed vocabulary in `engine/skills.py`. Each tribute also gets short notes explaining why. The profile is regenerated whenever the bio, age, height or gender change, or on `POST /api/tributes/{id}/regenerate`.
  - **Keyword profiler** (default, offline): regex rules in `profiling/keywords.py`. English only. Handles simple negation ("can't swim"). Age adjusts stats (children are weak but sneaky, the elderly frail but wise). The same bio always gives the same result.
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

## Party mode (drinking game)

Create a game with mode **Party**, tick "all players are of legal drinking age", and mark anyone who isn't drinking as **sober** (their drinks are logged as non-alcoholic).

**Each phase**
1. The Gamemaker (Claude, `DIRECTOR_MODEL`, default `claude-sonnet-5-5`) reads the whole game: bios, stats, skills, items, health, alliances, drinks so far and the recent log. It writes **one event per living player** with 2–4 options, and may add a phase-wide rule ("everyone in an alliance drinks a sip").
2. A player taps an option. The Gamemaker decides what happens:
   - **effects**: small changes applied right away (health −30..+50, hunger, thirst, items, alliances). Effects can never kill.
   - **drinks**: sips (0–5) and/or shots (0–2), for the chooser, someone else or everyone.
   - **fates**: deaths or serious injuries, for the chooser or anyone else. A fate is **not applied yet**. It becomes a red "Fate" card for the doomed player.
3. On a Fate card the player picks:
   - **Accept**: the fate happens, and they drink the base drink.
   - **Pay**: drink more (e.g. a shot instead of 2 sips), and the fate is cancelled.
   - **Challenge**: a real-world challenge the Gamemaker invents (arm wrestle another player, tongue twister…). A blue "Group decides" card appears, and the room taps won or lost.
   - **Dare**: a harmless dare; the group taps whether they did it.
   - Losing a challenge or refusing a dare: the fate happens, plus the base drink + 2 extra sips.
4. When every card is answered, advance to the next phase. The game ends when one tribute is left; the last tribute standing can't be killed by a fate, so there is always a victor.

**Limits** (set per game): `max_shots` per player (extra shots turn into 2 sips each) and `max_sips` per player (after that, every drink is water). The Gamemaker's prompt also forbids chugging, mixing drinks, and unsafe, sexual or out-of-the-room dares; you can tune the tone in `app/director/prompts.py`.

**Pacing**: `target_days` (default 5) tells the Gamemaker roughly when to wrap up. If it never does, the arena forces a finale after twice that many days.

**Safety net for bad AI output**: everything Claude returns is parsed and clamped (`director/schemas.py`) and checked against the real game state. Unknown or dead players are ignored, a player missing from the plan just "lies low", invalid output is retried once, and if the API fails the turn is rolled back (HTTP 502) so you can simply press the button again.

Party mode is not replayable (no seed), and each phase costs one Claude call plus one per answered event.

## Look and sound

The UI is an original take on a dystopian arena, not a copy of any film: no movie sounds, music, logos or quotes.

- **Type:** Forum (carved Roman capitals) for headings, Fira Sans Condensed for everything you interact with. Both are bundled, so the UI works offline, and both cover Cyrillic.
- **Colour means something:** bronze cards are events, red cards are fates, steel-blue cards are for the whole room to judge.
- **The cannon moment:** when a tribute dies, the screen darkens and shows their portrait and cause of death. Their face then joins the night-sky band of the fallen above the game. Click to skip one, or press Esc to skip them all.
- **Sounds** (`sound.js`) are generated live with the Web Audio API: a cannon for each death, a gong at dawn, wind at nightfall, a low swell when a fate card appears, a chime when someone escapes, a glass clink for drinks, and a short fanfare for the victor. Toggle with the Sound button; the setting is remembered per browser.

## ML hook

`engine/policies.py` defines a `DecisionPolicy` protocol. `HeuristicPolicy` is the default. Write e.g. `ModelPolicy.choose(ctx, participant, choice) -> option_key` and return it from `get_policy()`.

The `choices` table already stores every decision (human and bot): event, prompt, options, context, chosen option, who decided, and the outcome. Together with participant state and the `game_events` log, that's your training dataset (`GET /api/games/{id}/choices`).

## API overview

| Method | Path | |
|---|---|---|
| GET/POST | `/api/tributes` | list / create: `{name, bio, age?, gender?, height_cm?}` |
| POST | `/api/tributes/profile-preview` | stats a bio would produce, nothing saved |
| POST | `/api/tributes/{id}/regenerate` | re-run profiling |
| GET/PATCH/DELETE | `/api/tributes/{id}` | |
| POST | `/api/tributes/{id}/photo` | multipart `file` (jpeg/png/webp/gif, max 5 MB) |
| GET/POST | `/api/arenas` | |
| GET | `/api/arenas/hazards` | known hazard keys |
| GET/POST | `/api/games` | create: `{name, arena_id, mode, seed?, tributes: [{tribute_id, controller, sober}]}`, 2–12 tributes. Party mode also takes `players_are_adults` (required), `language`, `target_days`, `max_shots`, `max_sips` |
| GET | `/api/games/{id}` | state + pending choices |
| POST | `/api/games/{id}/advance` | run next phase |
| POST | `/api/games/{id}/choices/{choice_id}` | `{option}`. Party mode choice kinds: `event`, `escape`, `judge` |
| GET | `/api/games/{id}/events?after_id=` | narrative log (poll with `after_id`) |
| GET | `/api/games/{id}/choices` | full decision history |
| GET | `/api/games/{id}/drinks` | the drinking tab (party mode) |

## Known limitations / next steps

- When a human tribute is the *target* of an alliance offer or encounter, the initiator decides. Only the initiator gets a prompt.
- No auth yet: anyone with the URL can play any game. In party mode everyone taps on one shared screen, so nothing stops a player answering someone else's card.
- Party mode has only been tested with a scripted stand-in for Claude; real Gamemaker output may need prompt tuning.
- Stats live on the tribute, so editing a bio while that tribute is in a running game changes them mid-game. Snapshot stats into `participants` when a game starts if that matters.
- Tributes created before migration `0002` keep their hand-entered stats (shown as "manual") until you click Regenerate.
- Photos live on a Docker volume (`uploads`). Move them to S3/MinIO before deploying anywhere real.
