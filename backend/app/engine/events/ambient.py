"""Automatic events: no decision, just things that happen."""

from app.engine.context import TurnContext
from app.engine.events.base import AutoEvent
from app.engine.items import ALL_ITEMS, pretty
from app.models import Participant


class Forage(AutoEvent):
    key = "forage"
    phases = ("day",)

    def run(self, ctx: TurnContext, p: Participant) -> None:
        if ctx.check(p, "survival", 16 - ctx.arena.food_availability // 2, ("foraging",)):
            p.hunger = max(0, p.hunger - 25)
            ctx.log(f"{ctx.n(p)} finds some edible roots.", self.key, p)
        else:
            ctx.log(f"{ctx.n(p)} looks for food but finds nothing.", self.key, p)


class FindSupply(AutoEvent):
    key = "find_supply"

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 0.7

    def run(self, ctx: TurnContext, p: Participant) -> None:
        item = ctx.rng.choice(ALL_ITEMS)
        ctx.give(p, item)
        ctx.log(f"{ctx.n(p)} finds a {pretty(item)} in an abandoned camp.", self.key, p)


class Rest(AutoEvent):
    key = "rest"
    phases = ("night",)

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 3.0

    def run(self, ctx: TurnContext, p: Participant) -> None:
        cold = ctx.arena.climate == "cold"
        if cold and "sleeping_bag" not in p.inventory:
            if ctx.damage(p, 10, "Froze to death in the night"):
                return
            ctx.log(f"{ctx.n(p)} shivers through the night without shelter.", self.key, p)
            return
        ctx.heal(p, 15)
        spot = ctx.rng.choice(["high in a tree", "in a hidden cave", "under a pile of leaves", "in a ditch"])
        ctx.log(f"{ctx.n(p)} sleeps {spot}.", self.key, p)


class FirstAid(AutoEvent):
    key = "first_aid"

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 5.0 if p.health < 50 and "first_aid" in p.inventory else 0.0

    def run(self, ctx: TurnContext, p: Participant) -> None:
        ctx.take(p, "first_aid")
        ctx.heal(p, 40)
        ctx.log(f"{ctx.n(p)} patches up their wounds with a first aid kit.", self.key, p)


class Wander(AutoEvent):
    key = "wander"

    LINES = [
        "{name} climbs a ridge to scout the arena.",
        "{name} sharpens a stick into a crude spear.",
        "{name} watches the sky and thinks of home.",
        "{name} covers their tracks with branches.",
        "{name} practises with what little they have.",
    ]

    def run(self, ctx: TurnContext, p: Participant) -> None:
        ctx.log(ctx.rng.choice(self.LINES).format(name=ctx.n(p)), self.key, p)
