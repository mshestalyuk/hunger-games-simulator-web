# Hunger Games Simulator

A web-based Hunger Games simulator. You create up to 12 tributes by writing a short bio (plus optional photo, age and height). Their stats and skills are generated from the bio. Then you pick an arena and run the Games turn by turn (day, night, day...). Tributes you control get decisions to make ("Maks, Misha wants to team up", "Oleksii, you have no water, will you drink from the river?"). Bots decide for themselves.

## Requirements

- Docker with the Compose plugin
- (local backend development only) [uv](https://docs.astral.sh/uv/) and Python 3.12+

## 1. Configure

```bash
cp .env.example .env   # optional, every value has a default
```

To have Claude generate stats from bios (works in any language, including Ukrainian and Polish), set `ANTHROPIC_API_KEY` in `.env`. Without it, offline English keyword rules are used.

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
│   │   ├── models/             # Tribute, Arena, Game, Participant, GameEvent, Choice
│   │   ├── schemas/            # Pydantic request/response models
│   │   ├── api/routes/         # tributes, arenas, games
│   │   ├── engine/             # the simulation (no HTTP inside, easy to test / reuse)
│   │   │   ├── simulation.py   # game loop: advance(), resolve_choice()
│   │   │   ├── context.py      # per-turn toolbox: stat checks, damage, fights, logging
│   │   │   ├── events/         # one file per family of events
│   │   │   ├── hazards.py      # arena-wide disasters
│   │   │   ├── items.py        # weapons and supplies
│   │   │   └── policies.py     # how bots decide (ML hook)
│   │   └── seed/arenas.py      # arena "database"
│   └── tests/
└── frontend/                   # bare-minimum static UI (plain HTML/JS) behind nginx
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
| GET/POST | `/api/games` | create: `{name, arena_id, seed?, tributes: [{tribute_id, controller}]}`, 2–12 tributes |
| GET | `/api/games/{id}` | state + pending choices |
| POST | `/api/games/{id}/advance` | run next phase |
| POST | `/api/games/{id}/choices/{choice_id}` | `{option}` |
| GET | `/api/games/{id}/events?after_id=` | narrative log (poll with `after_id`) |
| GET | `/api/games/{id}/choices` | full decision history |

## Known limitations / next steps

- When a human tribute is the *target* of an alliance offer or encounter, the initiator decides. Only the initiator gets a prompt.
- No auth yet: anyone with the URL can play any game.
- Stats live on the tribute, so editing a bio while that tribute is in a running game changes them mid-game. Snapshot stats into `participants` when a game starts if that matters.
- Tributes created before migration `0002` keep their hand-entered stats (shown as "manual") until you click Regenerate.
- Photos live on a Docker volume (`uploads`). Move them to S3/MinIO before deploying anywhere real.
