"""Event building blocks.

Two kinds of events:
  * AutoEvent   — happens to a tribute without a decision (forage, rest, find item).
  * ChoiceEvent — builds a prompt with options; the tribute (human or bot) decides,
                  then `resolve` applies the outcome.

To add a new event: subclass one of these, give it a unique `key`, and add an
instance to EVENTS in engine/events/__init__.py.
"""

from dataclasses import dataclass, field
from typing import ClassVar

from app.engine.context import TurnContext
from app.models import Participant


@dataclass
class Option:
    key: str
    label: str


@dataclass
class ChoiceSpec:
    prompt: str
    options: list[Option]
    context: dict = field(default_factory=dict)
    # Other participants pulled into this event (they won't get their own event this turn)
    involved: list[Participant] = field(default_factory=list)


class BaseEvent:
    key: ClassVar[str]
    phases: ClassVar[tuple[str, ...]] = ("day", "night")

    def weight(self, ctx: TurnContext, p: Participant) -> float:
        """Relative chance of this event for participant p. 0 = not applicable."""
        return 1.0


class AutoEvent(BaseEvent):
    def run(self, ctx: TurnContext, p: Participant) -> None:
        raise NotImplementedError


class ChoiceEvent(BaseEvent):
    def build(self, ctx: TurnContext, p: Participant) -> ChoiceSpec | None:
        """Return None if the event can't happen after all (e.g. no valid partner)."""
        raise NotImplementedError

    def resolve(self, ctx: TurnContext, p: Participant, option: str, context: dict) -> str:
        """Apply the chosen option and return the narrative outcome."""
        raise NotImplementedError
