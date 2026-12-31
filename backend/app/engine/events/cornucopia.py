from app.engine.context import TurnContext
from app.engine.events.base import ChoiceEvent, ChoiceSpec, Option
from app.engine.items import SUPPLIES, WEAPONS
from app.models import Participant


class Cornucopia(ChoiceEvent):
    """Opening bloodbath: every tribute decides on turn 1."""

    key = "cornucopia"
    phases = ("day",)

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        return 1000.0 if ctx.game.turn == 1 else 0.0

    def build(self, ctx: TurnContext, p: Participant) -> ChoiceSpec:
        return ChoiceSpec(
            prompt=ctx.t("corn.prompt", name=ctx.n(p)),
            options=[
                Option("run", ctx.t("corn.run")),
                Option("grab_nearby", ctx.t("corn.grab")),
                Option("flee", ctx.t("corn.flee")),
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
                return ctx.t("corn.run_ok", name=name, weapon=ctx.item(weapon), supply=ctx.item(supply))
            if ctx.damage(p, ctx.rng.randint(30, 80), ctx.t("corn.cause")):
                return ctx.t("corn.run_dead", name=name)
            return ctx.t("corn.run_hurt", name=name)
        if option == "grab_nearby":
            if ctx.check(p, "survival", 11):
                supply = ctx.rng.choice(SUPPLIES)
                ctx.give(p, supply)
                return ctx.t("corn.grab_ok", name=name, supply=ctx.item(supply))
            ctx.damage(p, 15, ctx.t("corn.grab_cause"))
            return ctx.t("corn.grab_fail", name=name)
        # flee
        if ctx.check(p, "intelligence", 14, ("navigation",)):
            p.thirst = 0
            return ctx.t("corn.flee_stream", name=name)
        return ctx.t("corn.flee_hide", name=name)
