import random

from app.engine.context import TurnContext
from app.engine.events import Thirst
from app.models import Arena, Game, Participant, Tribute


def _ctx(arena: Arena, inventory: list[str]) -> tuple[TurnContext, Participant]:
    tribute = Tribute(name="Oleksii", strength=5, agility=5, intelligence=5, charisma=5,
                      survival=5, stealth=5, skills=[])
    p = Participant(id=1, tribute=tribute, controller="human", alive=True, health=100,
                    hunger=0, thirst=80, inventory=inventory, kills=0)
    game = Game(arena=arena, turn=3, seed=1, participants=[p])
    return TurnContext(session=None, game=game, rng=random.Random(0)), p  # type: ignore[arg-type]


def test_thirst_options_depend_on_arena_and_inventory():
    river = Arena(name="r", terrain="forest", climate="temperate", water_availability=5, water_safety=0,
                  food_availability=5, hazards=[], features=["river"])
    desert = Arena(name="d", terrain="desert", climate="hot", water_availability=1, water_safety=0,
                   food_availability=1, hazards=[], features=[])

    ctx, p = _ctx(river, ["iodine"])
    keys = [o.key for o in Thirst().build(ctx, p).options]
    assert keys == ["drink_river", "purify", "search"]

    ctx, p = _ctx(desert, ["water_bottle"])
    keys = [o.key for o in Thirst().build(ctx, p).options]
    assert keys == ["drink_bottle", "search"]


def test_purify_consumes_iodine_and_quenches_thirst():
    river = Arena(name="r", terrain="forest", climate="temperate", water_availability=5, water_safety=0,
                  food_availability=5, hazards=[], features=["river"])
    ctx, p = _ctx(river, ["iodine"])
    Thirst().resolve(ctx, p, "purify", {})
    assert p.thirst == 0 and "iodine" not in p.inventory and p.health == 100


def test_height_affects_stealth_and_strength():
    arena = Arena(name="x", terrain="forest", climate="temperate", water_availability=5, water_safety=5,
                  food_availability=5, hazards=[], features=[])
    ctx, p = _ctx(arena, [])
    p.tribute.height_cm = 195
    assert ctx.stat(p, "stealth") == 4 and ctx.stat(p, "strength") == 6
