"""Gemini as the party-mode Gamemaker. Same prompts and output schemas as Claude."""

import json
import logging
import time

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from app.director import prompts
from app.director.claude import DirectorError
from app.director.schemas import PLAN_TURN_TOOL, RESOLVE_TOOL, Resolution, TurnPlan

log = logging.getLogger(__name__)


def make_client(api_key: str, timeout_s: int = 120) -> genai.Client:
    """The SDK's defaults are no timeout and no retries: one slow answer can hang a request
    forever. Set a timeout and retry briefly on rate limits / overload."""
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(
        timeout=timeout_s * 1000,  # milliseconds
        retry_options=types.HttpRetryOptions(attempts=3, initial_delay=2.0, max_delay=10.0,
                                             http_status_codes=[429, 500, 502, 503, 504]),
    ))


class GeminiDirector:
    def __init__(self, api_key: str, model: str, client: genai.Client | None = None, thinking: str | None = "low"):
        self.model = model
        self.thinking = thinking
        self.client = client or make_client(api_key)

    def plan_turn(self, state: dict, *, language: str, pacing: str) -> TurnPlan:
        system = prompts.PLAN.format(language=language, pacing=pacing)
        return self._call(system, PLAN_TURN_TOOL["input_schema"], {"game": state}, TurnPlan)

    def resolve(self, state: dict, event: dict, option: dict, *, language: str, pacing: str) -> Resolution:
        system = prompts.RESOLVE.format(language=language, pacing=pacing)
        payload = {"game": state, "event": event, "chosen_option": option}
        return self._call(system, RESOLVE_TOOL["input_schema"], payload, Resolution)

    def _call[T: BaseModel](self, system: str, schema: dict, payload: dict, model: type[T]) -> T:
        return call_gemini_json(self.client, self.model, system, schema, payload, model, DirectorError,
                                thinking=self.thinking, label=f"Gamemaker {model.__name__}")


def call_gemini_json[T: BaseModel](client: genai.Client, model_name: str, system: str, schema: dict,
                                   payload: dict, model: type[T], error_cls: type[Exception],
                                   thinking: str | None = "low", label: str = "call") -> T:
    """JSON-mode call with a response schema, validated with pydantic.

    - thinking: Gemini thinking level ("low" keeps the party moving; None = model default, often "high").
    - Output that doesn't validate is retried once.
    - If Gemini rejects the request config (HTTP 400: schema or thinking level), it retries once in
      plain JSON mode with the schema written into the instructions and default thinking.
    """
    content = json.dumps(payload, ensure_ascii=False)
    strict = True
    last_error: Exception | None = None
    for attempt in range(3):
        if strict:
            config = types.GenerateContentConfig(
                system_instruction=system, response_mime_type="application/json", response_json_schema=schema,
                thinking_config=types.ThinkingConfig(thinking_level=thinking) if thinking else None)
        else:
            config = types.GenerateContentConfig(
                system_instruction=f"{system}\n\nAnswer with one JSON object matching this JSON Schema:\n{json.dumps(schema)}",
                response_mime_type="application/json")
        started = time.monotonic()
        try:
            response = client.models.generate_content(model=model_name, contents=content, config=config)
            log.info("Gemini %s (%s) answered in %.1fs", label, model_name, time.monotonic() - started)
            return model.model_validate(json.loads(response.text or ""))
        except (ValidationError, json.JSONDecodeError) as exc:
            log.warning("Gemini returned unusable output (attempt %d): %s", attempt + 1, exc)
            last_error = exc
            if attempt >= 1:
                break
        except errors.ClientError as exc:
            if strict and exc.code == 400:
                log.warning("Gemini rejected the request config, retrying in plain JSON mode: %s", exc)
                strict = False
                last_error = exc
                continue
            raise error_cls(f"Gemini API error: {exc}") from exc
        except errors.APIError as exc:
            raise error_cls(f"Gemini API error: {exc}") from exc
        except Exception as exc:  # timeouts and network errors from the HTTP layer
            log.warning("Gemini %s failed after %.1fs: %r", label, time.monotonic() - started, exc)
            raise error_cls(f"Gemini didn't answer: {exc!r}") from exc
    raise error_cls(f"Gemini output was invalid: {last_error}")
