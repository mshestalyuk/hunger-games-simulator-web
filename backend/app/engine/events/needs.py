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
            options.append(Option("drink_bottle", "Drink from your water bottle"))
        if river:
            options.append(Option("drink_river", "Drink straight from the river"))
            if "iodine" in p.inventory:
                options.append(Option("purify", "Purify river water with iodine first"))
        options.append(Option("search", "Keep searching for a cleaner source"))
        hint = " You can hear a river nearby." if river else ""
        return ChoiceSpec(
            prompt=f"{ctx.n(p)}, your lips are cracked and your head is pounding. You need water.{hint}",
            options=options,
        )

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        name = ctx.n(p)
        if option == "drink_bottle" and ctx.take(p, "water_bottle"):
            p.thirst = max(0, p.thirst - 60)
            return f"{name} drains the water bottle."
        if option == "purify" and ctx.take(p, "iodine"):
            p.thirst = 0
            return f"{name} purifies the river water and drinks safely."
        if option == "drink_river":
            p.thirst = 0
            if ctx.rng.random() < ctx.arena.water_safety / 10:
                return f"{name} drinks from the river. The water is clean."
            if ctx.check(p, "survival", 14, ("survival", "medicine")):
                ctx.damage(p, 10, "Died from contaminated water")
                return f"{name} drinks from the river and gets stomach cramps, but recovers."
            if ctx.damage(p, 40, "Poisoned by contaminated river water"):
                return f"{name} drinks from the river. The water was poisoned."
            return f"{name} drinks from the river and gets violently sick."
        # search
        if ctx.check(p, "survival", 18 - ctx.arena.water_availability, ("tracking", "survival")):
            p.thirst = max(0, p.thirst - 50)
            return f"{name} follows the moss and finds a clean spring."
        p.thirst = min(100, p.thirst + 10)
        ctx.damage(p, 5, "Died of dehydration")
        return f"{name} searches for hours and finds no water."


class Hunger(ChoiceEvent):
    key = "hunger"

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 0.0 if p.hunger < 40 else p.hunger / 25

    def build(self, ctx: TurnContext, p: Participant) -> ChoiceSpec:
        options: list[Option] = []
        if "food_pack" in p.inventory:
            options.append(Option("eat_food_pack", "Eat your food pack"))
        options.append(Option("eat_berries", "Eat the unfamiliar dark berries growing nearby"))
        if best_weapon(p.inventory):
            options.append(Option("hunt", "Go hunting"))
        options.append(Option("forage", "Forage for roots and plants"))
        return ChoiceSpec(prompt=f"{ctx.n(p)}, your stomach is cramping from hunger.", options=options)

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        name = ctx.n(p)
        if option == "eat_food_pack" and ctx.take(p, "food_pack"):
            p.hunger = max(0, p.hunger - 60)
            return f"{name} eats the food pack."
        if option == "eat_berries":
            if ctx.check(p, "intelligence", 14, ("botany", "plants")):
                p.hunger = max(0, p.hunger - 40)
                return f"{name} picks only the safe berries and eats well."
            if ctx.rng.random() < 0.4:
                if ctx.damage(p, 50, "Ate poisonous berries"):
                    return f"{name} eats the berries. They were poisonous."
                return f"{name} eats the berries and spends the day vomiting."
            p.hunger = max(0, p.hunger - 30)
            return f"{name} eats the berries. Luckily, they were safe."
        if option == "hunt":
            if ctx.check(p, "agility", 14, ("hunting", "archery", "trapping"), bonus=2):
                p.hunger = 0
                return f"{name} hunts down a rabbit and eats well."
            p.hunger = min(100, p.hunger + 5)
            return f"{name} wastes hours hunting and catches nothing."
        # forage
        if ctx.check(p, "survival", 18 - ctx.arena.food_availability, ("foraging", "botany")):
            p.hunger = max(0, p.hunger - 25)
            return f"{name} digs up some edible roots."
        return f"{name} forages and finds nothing."
