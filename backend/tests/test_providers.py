"""Choosing the AI provider: per-game Gamemaker, Gemini adapters, profiler selection."""

import json
from types import SimpleNamespace

import pytest
from google.genai import errors

from app.config import get_settings
from app.director import DirectorError, get_directors
from app.director.gemini import GeminiDirector
from app.main import app
from app.profiling import get_profiler, profiler_name
from app.profiling.base import ProfileInput
from app.profiling.gemini import GeminiProfiler
from test_party import FakeDirector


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


PLAN = {"narration": "Fog.", "drinks": [], "events": [
    {"participant_id": 1, "involves": [], "prompt": "p", "options": [{"key": "a", "label": "A"}, {"key": "b", "label": "B"}]}]}


def _client_error(code=400):
    return errors.ClientError(code, {"error": {"code": code, "message": "bad schema", "status": "INVALID_ARGUMENT"}})


# ---- Gemini Gamemaker ----------------------------------------------------------

def test_gemini_director_sends_schema_and_language():
    fake = FakeGemini(PLAN)
    plan = GeminiDirector("k", "gemini-4-hydrogen", client=fake).plan_turn({"x": 1}, language="Polish", pacing="soon")
    assert plan.events[0].participant_id == 1
    call = fake.calls[0]
    assert call["model"] == "gemini-4-hydrogen"
    assert call["config"].response_mime_type == "application/json"
    assert call["config"].response_json_schema["required"] == ["events", "drinks"]
    assert "Polish" in call["config"].system_instruction


def test_gemini_director_retries_bad_json_then_gives_up():
    fake = FakeGemini("not json", PLAN)
    assert GeminiDirector("k", "m", client=fake).plan_turn({}, language="English", pacing="").narration == "Fog."
    with pytest.raises(DirectorError):
        GeminiDirector("k", "m", client=FakeGemini("{}", "{}")).plan_turn({}, language="English", pacing="")


def test_gemini_director_falls_back_when_schema_rejected():
    fake = FakeGemini(_client_error(400), PLAN)
    plan = GeminiDirector("k", "m", client=fake).plan_turn({}, language="English", pacing="")
    assert plan.narration == "Fog."
    retry = fake.calls[1]["config"]
    assert retry.response_json_schema is None and "JSON Schema" in retry.system_instruction


def test_gemini_auth_error_is_a_director_error():
    with pytest.raises(DirectorError):
        GeminiDirector("k", "m", client=FakeGemini(_client_error(403))).plan_turn({}, language="English", pacing="")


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


# ---- per-game Gamemaker choice -----------------------------------------------

def _party_body(client, ids, **extra):
    arena_id = client.get("/api/arenas").json()[0]["id"]
    return {"name": "P", "arena_id": arena_id, "mode": "party", "players_are_adults": True,
            "tributes": [{"tribute_id": t} for t in ids], **extra}


def test_each_game_uses_its_own_gamemaker(client, make_tributes):
    claude, gemini = FakeDirector(), FakeDirector()
    calls = []
    claude.plan_turn = lambda *a, _f=claude.plan_turn, **k: (calls.append("claude"), _f(*a, **k))[1]
    gemini.plan_turn = lambda *a, _f=gemini.plan_turn, **k: (calls.append("gemini"), _f(*a, **k))[1]
    app.dependency_overrides[get_directors] = lambda: {"claude": claude, "gemini": gemini}
    try:
        ids = make_tributes(3)
        g1 = client.post("/api/games", json=_party_body(client, ids, ai_provider="gemini")).json()
        g2 = client.post("/api/games", json=_party_body(client, ids)).json()  # default: first configured
        assert g1["ai_provider"] == "gemini" and g2["ai_provider"] == "claude"
        client.post(f"/api/games/{g1['id']}/advance")
        client.post(f"/api/games/{g2['id']}/advance")
        assert calls == ["gemini", "claude"]
    finally:
        app.dependency_overrides.pop(get_directors, None)


def test_unconfigured_provider_is_refused(client, make_tributes):
    app.dependency_overrides[get_directors] = lambda: {"claude": FakeDirector()}
    try:
        r = client.post("/api/games", json=_party_body(client, make_tributes(2), ai_provider="gemini"))
        assert r.status_code == 400 and "GEMINI_API_KEY" in r.json()["detail"]
    finally:
        app.dependency_overrides.pop(get_directors, None)


def test_ai_status_endpoint(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    get_settings.cache_clear()
    try:
        body = client.get("/api/ai").json()
        assert {p["id"]: p["configured"] for p in body["providers"]} == {"claude": False, "gemini": True, "builtin": True}
        assert body["profiler"] == "gemini"
    finally:
        get_settings.cache_clear()


# ---- speed and hangs (a real game hit nginx's 60s timeout waiting on Gemini) ---

def test_gemini_uses_low_thinking_by_default_and_can_be_changed():
    fake = FakeGemini(PLAN, PLAN)
    GeminiDirector("k", "m", client=fake).plan_turn({}, language="English", pacing="")
    assert fake.calls[0]["config"].thinking_config.thinking_level.value.lower() == "low"
    GeminiDirector("k", "m", client=fake, thinking=None).plan_turn({}, language="English", pacing="")
    assert fake.calls[1]["config"].thinking_config is None


def test_gemini_network_timeout_becomes_a_director_error():
    import httpx
    with pytest.raises(DirectorError, match="didn't answer"):
        GeminiDirector("k", "m", client=FakeGemini(httpx.ReadTimeout("slow"))).plan_turn({}, language="English", pacing="")


def test_gemini_client_has_timeout_and_retries():
    from app.director.gemini import make_client
    opts = make_client("k")._api_client._http_options
    assert opts.timeout == 120_000 and opts.retry_options.attempts == 3 and 429 in opts.retry_options.http_status_codes


def test_root_redirects_to_api_docs(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/docs"
