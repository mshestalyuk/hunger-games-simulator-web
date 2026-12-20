from app.engine.events.ambient import FindSupply, FirstAid, Forage, Rest, Wander
from app.engine.events.base import AutoEvent, BaseEvent, ChoiceEvent, ChoiceSpec, Option
from app.engine.events.cornucopia import Cornucopia
from app.engine.events.needs import Hunger, Thirst
from app.engine.events.social import AllianceOffer, Encounter

# Register new events here.
EVENTS: list[BaseEvent] = [
    Cornucopia(),
    AllianceOffer(),
    Encounter(),
    Thirst(),
    Hunger(),
    Forage(),
    FindSupply(),
    Rest(),
    FirstAid(),
    Wander(),
]

CHOICE_EVENTS: dict[str, ChoiceEvent] = {e.key: e for e in EVENTS if isinstance(e, ChoiceEvent)}

__all__ = ["EVENTS", "CHOICE_EVENTS", "AutoEvent", "BaseEvent", "ChoiceEvent", "ChoiceSpec", "Option"]
