"""Automatic events: no decision, just things that happen."""

from app import i18n
from app.engine.context import TurnContext
from app.engine.events.base import AutoEvent
from app.engine.items import ALL_ITEMS
from app.models import Participant


class Forage(AutoEvent):
    key = "forage"
    phases = ("day",)

    def run(self, ctx: TurnContext, p: Participant) -> None:
        if ctx.check(p, "survival", 16 - ctx.arena.food_availability // 2, ("foraging",)):
            p.hunger = max(0, p.hunger - 25)
            ctx.log(ctx.t("amb.roots", name=ctx.n(p)), self.key, p)
        else:
            ctx.log(ctx.t("amb.no_food", name=ctx.n(p)), self.key, p)


class FindSupply(AutoEvent):
    key = "find_supply"

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 0.7

    def run(self, ctx: TurnContext, p: Participant) -> None:
        item = ctx.rng.choice(ALL_ITEMS)
        ctx.give(p, item)
        ctx.log(ctx.t("amb.found", name=ctx.n(p), item=ctx.item(item)), self.key, p)


class Rest(AutoEvent):
    key = "rest"
    phases = ("night",)
    SPOTS = ["high in a tree", "in a hidden cave", "under a pile of leaves", "in a ditch"]

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 3.0

    def run(self, ctx: TurnContext, p: Participant) -> None:
        cold = ctx.arena.climate == "cold"
        if cold and "sleeping_bag" not in p.inventory:
            if ctx.damage(p, 10, ctx.t("amb.cause_cold")):
                return
            ctx.log(ctx.t("amb.shiver", name=ctx.n(p)), self.key, p)
            return
        ctx.heal(p, 15)
        spot = ctx.rng.choice(self.SPOTS)
        if ctx.locale == "uk":
            spot = i18n.SPOTS_UK[spot]
        ctx.log(ctx.t("amb.sleeps", name=ctx.n(p), spot=spot), self.key, p)


class FirstAid(AutoEvent):
    key = "first_aid"

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 5.0 if p.health < 50 and "first_aid" in p.inventory else 0.0

    def run(self, ctx: TurnContext, p: Participant) -> None:
        ctx.take(p, "first_aid")
        ctx.heal(p, 40)
        ctx.log(ctx.t("amb.first_aid", name=ctx.n(p)), self.key, p)


class Wander(AutoEvent):
    key = "wander"

    def run(self, ctx: TurnContext, p: Participant) -> None:
        line = ctx.rng.choice(["amb.wander_1", "amb.wander_2", "amb.wander_3", "amb.wander_4", "amb.wander_5"])
        ctx.log(ctx.t(line, name=ctx.n(p)), self.key, p)
