import json
import logging
import time
from typing import Protocol

import anthropic
from pydantic import BaseModel, ValidationError

from app.director import prompts
from app.director.schemas import PLAN_TURN_TOOL, RESOLVE_TOOL, Resolution, TurnPlan

log = logging.getLogger(__name__)


class DirectorError(Exception):
    """The Gamemaker couldn't produce a usable answer (API down, bad output...)."""


class Director(Protocol):
    def plan_turn(self, state: dict, *, language: str, pacing: str) -> TurnPlan: ...

    def resolve(self, state: dict, event: dict, option: dict, *, language: str, pacing: str) -> Resolution: ...


class ClaudeDirector:
    def __init__(self, api_key: str, model: str, client: anthropic.Anthropic | None = None):
        self.model = model
        self.client = client or anthropic.Anthropic(api_key=api_key, timeout=120.0, max_retries=2)

    def plan_turn(self, state: dict, *, language: str, pacing: str) -> TurnPlan:
        system = prompts.PLAN.format(language=language, pacing=pacing)
        return self._call(system, PLAN_TURN_TOOL, {"game": state}, TurnPlan, max_tokens=4000)

    def resolve(self, state: dict, event: dict, option: dict, *, language: str, pacing: str) -> Resolution:
        system = prompts.RESOLVE.format(language=language, pacing=pacing)
        payload = {"game": state, "event": event, "chosen_option": option}
        return self._call(system, RESOLVE_TOOL, payload, Resolution, max_tokens=2500)

    def _call[T: BaseModel](self, system: str, tool: dict, payload: dict, model: type[T], max_tokens: int) -> T:
        content = json.dumps(payload, ensure_ascii=False)
        last_error: Exception | None = None
        for attempt in range(2):  # one retry if the output doesn't validate
            started = time.monotonic()
            try:
                response = self.client.messages.create(
                    model=self.model, max_tokens=max_tokens, system=system,
                    tools=[tool], tool_choice={"type": "tool", "name": tool["name"]},
                    messages=[{"role": "user", "content": content}],
                )
                log.info("Claude Gamemaker %s (%s) answered in %.1fs", model.__name__, self.model, time.monotonic() - started)
                block = next(b for b in response.content if b.type == "tool_use")
                return model.model_validate(block.input)
            except (ValidationError, StopIteration) as exc:
                log.warning("Gamemaker returned unusable output (attempt %d): %s", attempt + 1, exc)
                last_error = exc
            except anthropic.APIError as exc:
                raise DirectorError(f"Claude API error: {exc}") from exc
        raise DirectorError(f"Gamemaker output was invalid twice: {last_error}")
