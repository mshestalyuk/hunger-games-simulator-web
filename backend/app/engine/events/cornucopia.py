from app.engine.context import TurnContext
from app.engine.events.base import ChoiceEvent, ChoiceSpec, Option
from app.engine.items import SUPPLIES, WEAPONS, pretty
from app.models import Participant


class Cornucopia(ChoiceEvent):
    """Opening bloodbath: every tribute decides on turn 1."""

    key = "cornucopia"
    phases = ("day",)

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 1000.0 if ctx.game.turn == 1 else 0.0

    def build(self, ctx: TurnContext, p: Participant) -> ChoiceSpec:
        return ChoiceSpec(
            prompt=(f"The gong sounds. {ctx.n(p)}, the Cornucopia is piled with weapons and supplies, "
                    "but the others are already sprinting toward it. What do you do?"),
            options=[
                Option("run", "Sprint into the Cornucopia for weapons"),
                Option("grab_nearby", "Grab a backpack near your plate, then run"),
                Option("flee", "Run straight for cover"),
            ],
        )

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        name = ctx.n(p)
        if option == "run":
            if ctx.check(p, "agility", 16, ("running",)):
                weapon = ctx.rng.choice(list(WEAPONS))
                supply = ctx.rng.choice(SUPPLIES)
                ctx.give(p, weapon)
                ctx.give(p, supply)
                return f"{name} reaches the Cornucopia first and escapes with a {pretty(weapon)} and a {pretty(supply)}."
            if ctx.damage(p, ctx.rng.randint(30, 80), "Killed in the bloodbath at the Cornucopia"):
                return f"{name} is caught in the bloodbath at the Cornucopia."
            return f"{name} is wounded in the chaos and escapes empty-handed."
        if option == "grab_nearby":
            if ctx.check(p, "survival", 11):
                supply = ctx.rng.choice(SUPPLIES)
                ctx.give(p, supply)
                return f"{name} snatches a backpack with a {pretty(supply)} inside and disappears into cover."
            ctx.damage(p, 15, "Killed near the Cornucopia")
            return f"{name} grabs at a backpack, takes a hit, and runs off with nothing."
        # flee
        if ctx.check(p, "intelligence", 14, ("navigation",)):
            p.thirst = 0
            return f"{name} runs from the Cornucopia and finds a quiet stream."
        return f"{name} runs from the Cornucopia and hides."
