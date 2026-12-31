"""AI bio readers: Gemini helpers, the Gemini profiler, and which reader is active."""

import json
from types import SimpleNamespace

import httpx
import pytest
from google.genai import errors
from pydantic import BaseModel

from app.config import get_settings
from app.profiling import get_profiler, profiler_name
from app.profiling.base import ProfileInput
from app.profiling.gemini import GeminiProfiler
from app.profiling.gemini_client import call_gemini_json, make_client


class FakeGemini:
    """Stands in for google.genai.Client: replies with queued JSON strings or exceptions."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(text=reply if isinstance(reply, str) else json.dumps(reply))


class Out(BaseModel):
    word: str


SCHEMA = {"type": "object", "properties": {"word": {"type": "string"}}, "required": ["word"]}


class Boom(Exception):
    pass


def _client_error(code=400):
    return errors.ClientError(code, {"error": {"code": code, "message": "bad schema", "status": "INVALID_ARGUMENT"}})


def _call(fake, **kw):
    return call_gemini_json(fake, "gemini-4-hydrogen", "Answer in Polish.", SCHEMA, {"x": 1}, Out, Boom, **kw)


# ---- the shared Gemini call -----------------------------------------------------

def test_gemini_call_sends_schema():
    fake = FakeGemini({"word": "tak"})
    assert _call(fake).word == "tak"
    call = fake.calls[0]
    assert call["model"] == "gemini-4-hydrogen"
    assert call["config"].response_mime_type == "application/json"
    assert call["config"].response_json_schema["required"] == ["word"]
    assert "Polish" in call["config"].system_instruction


def test_gemini_call_retries_bad_json_then_gives_up():
    assert _call(FakeGemini("not json", {"word": "ok"})).word == "ok"
    with pytest.raises(Boom):
        _call(FakeGemini("{}", "{}"))


def test_gemini_call_falls_back_when_schema_rejected():
    fake = FakeGemini(_client_error(400), {"word": "ok"})
    assert _call(fake).word == "ok"
    retry = fake.calls[1]["config"]
    assert retry.response_json_schema is None and "JSON Schema" in retry.system_instruction


def test_gemini_auth_error_and_timeout_raise():
    with pytest.raises(Boom):
        _call(FakeGemini(_client_error(403)))
    with pytest.raises(Boom, match="didn't answer"):
        _call(FakeGemini(httpx.ReadTimeout("slow")))


def test_gemini_uses_low_thinking_by_default_and_can_be_changed():
    fake = FakeGemini({"word": "a"}, {"word": "b"})
    _call(fake)
    assert fake.calls[0]["config"].thinking_config.thinking_level.value.lower() == "low"
    _call(fake, thinking=None)
    assert fake.calls[1]["config"].thinking_config is None


def test_gemini_client_has_timeout_and_retries():
    opts = make_client("k")._api_client._http_options
    assert opts.timeout == 120_000 and opts.retry_options.attempts == 3 and 429 in opts.retry_options.http_status_codes


# ---- Gemini profiler ----------------------------------------------------------

def test_gemini_profiler_and_fallback():
    out = {"stats": {"strength": 12, "agility": 7, "intelligence": 5, "charisma": 5, "survival": 6, "stealth": 3},
           "skills": ["archery", "laser_eyes"], "notes": ["Лучник"]}
    p = GeminiProfiler("k", "m", client=FakeGemini(out)).analyze(ProfileInput(bio="Лучник із Карпат"))
    assert p.source == "gemini" and p.stats["strength"] == 10 and p.skills == ["archery"]
    p = GeminiProfiler("k", "m", client=FakeGemini(_client_error(403))).analyze(ProfileInput(bio="Expert archer"))
    assert p.source == "keywords" and "archery" in p.skills


@pytest.mark.parametrize("env,expected", [
    ({}, "keywords"),
    ({"ANTHROPIC_API_KEY": "a"}, "claude"),
    ({"GEMINI_API_KEY": "g"}, "gemini"),
    ({"ANTHROPIC_API_KEY": "a", "GEMINI_API_KEY": "g"}, "claude"),
    ({"ANTHROPIC_API_KEY": "a", "GEMINI_API_KEY": "g", "PROFILER": "gemini"}, "gemini"),
    ({"GEMINI_API_KEY": "g", "PROFILER": "claude"}, "keywords"),  # asked for Claude, no key
    ({"ANTHROPIC_API_KEY": "a", "PROFILER": "keywords"}, "keywords"),
])
def test_profiler_selection(monkeypatch, env, expected):
    for var in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "PROFILER"):
        monkeypatch.delenv(var, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    get_profiler.cache_clear()
    try:
        assert profiler_name() == expected
        assert type(get_profiler()).__name__ == {"claude": "ClaudeProfiler", "gemini": "GeminiProfiler",
                                                 "keywords": "KeywordProfiler"}[expected]
    finally:
        get_settings.cache_clear()
        get_profiler.cache_clear()


def test_ai_status_endpoint(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("PROFILER", raising=False)
    get_settings.cache_clear()
    try:
        assert client.get("/api/ai").json() == {"profiler": "gemini"}
    finally:
        get_settings.cache_clear()


def test_root_redirects_to_api_docs(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/docs"
