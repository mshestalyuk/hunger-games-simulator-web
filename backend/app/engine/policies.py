"""How bot-controlled tributes decide.

This is the ML hook: implement DecisionPolicy with a trained model and return it
from get_policy(). The `choices` table already records situation + decision +
outcome for every decision (human and bot), which is your training data.
"""

from typing import Protocol

from app.engine.context import TurnContext
from app.models import Choice, Participant

# Which stat makes an option look attractive. None = neutral.
OPTION_STAT: dict[str, str | None] = {
    "run": "agility", "grab_nearby": "survival", "flee": "intelligence",
    "accept": "charisma", "decline": None, "ambush": "strength",
    "attack": "strength", "sneak_away": "stealth", "call_truce": "charisma",
    "drink_river": "survival", "search": "survival",
    "eat_berries": "intelligence", "hunt": "agility", "forage": "survival",
}
SAFE_OPTIONS = {"drink_bottle", "purify", "eat_food_pack"}


class DecisionPolicy(Protocol):
    def choose(self, ctx: TurnContext, p: Participant, choice: Choice) -> str: ...


class RandomPolicy:
    def choose(self, ctx: TurnContext, p: Participant, choice: Choice) -> str:
        return ctx.rng.choice(choice.options)["key"]


class HeuristicPolicy:
    """Picks the option that plays to the tribute's strongest stat, with some noise."""

    def choose(self, ctx: TurnContext, p: Participant, choice: Choice) -> str:
        def score(key: str) -> float:
            if key in SAFE_OPTIONS:
                return 12.0
            stat = OPTION_STAT.get(key)
            base = ctx.stat(p, stat) if stat else 5
            return base + ctx.rng.uniform(0, 4)

        return max((o["key"] for o in choice.options), key=score)


def get_policy() -> DecisionPolicy:
    return HeuristicPolicy()
