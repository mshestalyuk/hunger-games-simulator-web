"""Thirst and hunger decisions. Options depend on inventory and arena specialities."""

from app.engine.context import TurnContext
from app.engine.events.base import ChoiceEvent, ChoiceSpec, Option
from app.engine.items import best_weapon
from app.models import Participant


class Thirst(ChoiceEvent):
    key = "thirst"

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 0.0 if p.thirst < 40 else p.thirst / 20

    def _has_river(self, ctx: TurnContext) -> bool:
        return "river" in ctx.arena.features or "lake" in ctx.arena.features

    def build(self, ctx: TurnContext, p: Participant) -> ChoiceSpec:
        river = self._has_river(ctx)
        options: list[Option] = []
        if "water_bottle" in p.inventory:
            options.append(Option("drink_bottle", ctx.t("thirst.bottle")))
        if river:
            options.append(Option("drink_river", ctx.t("thirst.river")))
            if "iodine" in p.inventory:
                options.append(Option("purify", ctx.t("thirst.purify")))
        options.append(Option("search", ctx.t("thirst.search")))
        hint = ctx.t("thirst.hint") if river else ""
        return ChoiceSpec(prompt=ctx.t("thirst.prompt", name=ctx.n(p), hint=hint), options=options)

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        name = ctx.n(p)
        if option == "drink_bottle" and ctx.take(p, "water_bottle"):
            p.thirst = max(0, p.thirst - 60)
            return ctx.t("thirst.drank_bottle", name=name)
        if option == "purify" and ctx.take(p, "iodine"):
            p.thirst = 0
            return ctx.t("thirst.purified", name=name)
        if option == "drink_river":
            p.thirst = 0
            if ctx.rng.random() < ctx.arena.water_safety / 10:
                return ctx.t("thirst.clean", name=name)
            if ctx.check(p, "survival", 14, ("medicine",)):
                ctx.damage(p, 10, ctx.t("thirst.cause_cramps"))
                return ctx.t("thirst.cramps", name=name)
            if ctx.damage(p, 40, ctx.t("thirst.cause_poison")):
                return ctx.t("thirst.poisoned", name=name)
            return ctx.t("thirst.sick", name=name)
        # search
        if ctx.check(p, "survival", 18 - ctx.arena.water_availability, ("tracking", "navigation")):
            p.thirst = max(0, p.thirst - 50)
            return ctx.t("thirst.spring", name=name)
        p.thirst = min(100, p.thirst + 10)
        ctx.damage(p, 5, ctx.t("cause_dehydration"))
        return ctx.t("thirst.none", name=name)


class Hunger(ChoiceEvent):
    key = "hunger"

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 0.0 if p.hunger < 40 else p.hunger / 25

    def build(self, ctx: TurnContext, p: Participant) -> ChoiceSpec:
        options: list[Option] = []
        if "food_pack" in p.inventory:
            options.append(Option("eat_food_pack", ctx.t("hunger.pack")))
        options.append(Option("eat_berries", ctx.t("hunger.berries")))
        if best_weapon(p.inventory):
            options.append(Option("hunt", ctx.t("hunger.hunt")))
        options.append(Option("forage", ctx.t("hunger.forage")))
        return ChoiceSpec(prompt=ctx.t("hunger.prompt", name=ctx.n(p)), options=options)

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        name = ctx.n(p)
        if option == "eat_food_pack" and ctx.take(p, "food_pack"):
            p.hunger = max(0, p.hunger - 60)
            return ctx.t("hunger.ate_pack", name=name)
        if option == "eat_berries":
            if ctx.check(p, "intelligence", 14, ("botany",)):
                p.hunger = max(0, p.hunger - 40)
                return ctx.t("hunger.safe_berries", name=name)
            if ctx.rng.random() < 0.4:
                if ctx.damage(p, 50, ctx.t("hunger.cause_berries")):
                    return ctx.t("hunger.poison_dead", name=name)
                return ctx.t("hunger.poison_sick", name=name)
            p.hunger = max(0, p.hunger - 30)
            return ctx.t("hunger.lucky", name=name)
        if option == "hunt":
            if ctx.check(p, "agility", 14, ("hunting", "archery", "trapping"), bonus=2):
                p.hunger = 0
                return ctx.t("hunger.hunted", name=name)
            p.hunger = min(100, p.hunger + 5)
            return ctx.t("hunger.hunt_fail", name=name)
        # forage
        if ctx.check(p, "survival", 18 - ctx.arena.food_availability, ("foraging", "botany")):
            p.hunger = max(0, p.hunger - 25)
            return ctx.t("hunger.roots", name=name)
        return ctx.t("hunger.nothing", name=name)
