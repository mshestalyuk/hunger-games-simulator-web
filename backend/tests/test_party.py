from types import SimpleNamespace

import pytest

from app.director import ClaudeDirector, DirectorError, get_directors
from app.director.schemas import Resolution, TurnPlan
from app.main import app


class FakeDirector:
    """Scripted Gamemaker: 'fight' dooms the next living tribute, 'hide' is safe and costs a sip."""

    def __init__(self):
        self.fail = False
        self.extra_events: list[dict] = []

    def plan_turn(self, state, *, language, pacing):
        if self.fail:
            raise DirectorError("boom")
        alive = [t for t in state["tributes"] if t["alive"]]
        events = [{"participant_id": t["participant_id"], "involves": [], "prompt": f"{t['name']}, a stranger appears.",
                   "options": [{"key": "Fight!", "label": "Fight"}, {"key": "hide", "label": "Hide"}]} for t in alive]
        return TurnPlan.model_validate({"narration": "Rain falls.", "events": events + self.extra_events,
                                        "drinks": [{"participant_id": None, "sips": 1, "shots": 0, "reason": "the gong"}]})

    def resolve(self, state, event, option, *, language, pacing):
        alive = [t["participant_id"] for t in state["tributes"] if t["alive"]]
        me = event["decider_id"]
        if option["key"] == "hide":
            return Resolution.model_validate({"outcome": "Hidden.", "effects": [{"participant_id": me, "health_delta": 5}],
                                              "fates": [], "drinks": [{"participant_id": me, "sips": 1, "shots": 0, "reason": "coward"}]})
        victim = next(i for i in alive if i != me)
        return Resolution.model_validate({
            "outcome": "Blades flash.", "effects": [], "drinks": [],
            "fates": [{"participant_id": victim, "kind": "death", "cause": "Stabbed", "killer_id": me,
                       "fate_text": "A blade is at your throat.", "drink": {"sips": 2, "shots": 0},
                       "escape": {"pay": {"sips": 0, "shots": 1},
                                  "challenge": {"text": "Arm wrestle.", "opponent_id": me},
                                  "dare": "Sing the anthem.", "escaped_text": "They roll away just in time."}}],
        })


@pytest.fixture
def director():
    d = FakeDirector()
    app.dependency_overrides[get_directors] = lambda: {"claude": d}
    yield d
    app.dependency_overrides.pop(get_directors, None)


def _party(client, ids, **extra):
    arena_id = client.get("/api/arenas").json()[0]["id"]
    body = {"name": "Party", "arena_id": arena_id, "mode": "party", "players_are_adults": True,
            "tributes": [{"tribute_id": t, "controller": "bot"} for t in ids], **extra}
    r = client.post("/api/games", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _answer(client, game, choice, option):
    r = client.post(f"/api/games/{game['id']}/choices/{choice['id']}", json={"option": option})
    assert r.status_code == 200, r.text
    return r.json()


def _by_kind(game, kind):
    return [c for c in game["pending_choices"] if c["kind"] == kind]


def test_party_needs_api_key_and_adults(client, make_tributes):
    ids = make_tributes(3)
    arena_id = client.get("/api/arenas").json()[0]["id"]
    body = {"name": "P", "arena_id": arena_id, "mode": "party", "players_are_adults": True,
            "tributes": [{"tribute_id": t} for t in ids]}
    app.dependency_overrides[get_directors] = lambda: {}
    assert client.post("/api/games", json=body).status_code == 400
    app.dependency_overrides[get_directors] = lambda: {"claude": FakeDirector()}
    assert client.post("/api/games", json={**body, "players_are_adults": False}).status_code == 422
    app.dependency_overrides.pop(get_directors)


def test_every_player_gets_an_event(client, make_tributes, director):
    ids = make_tributes(4)
    game = _party(client, ids)
    assert all(p["controller"] == "human" for p in game["participants"])  # bots not allowed in party mode
    game = client.post(f"/api/games/{game['id']}/advance").json()
    events = _by_kind(game, "event")
    assert game["status"] == "awaiting_choices" and len(events) == 4
    assert [o["key"] for o in events[0]["options"]] == ["fight", "hide"]  # keys sanitized
    assert all(p["sips"] == 1 for p in game["participants"])  # phase-wide drink
    assert client.post(f"/api/games/{game['id']}/advance").status_code == 409


def test_fate_escape_by_paying(client, make_tributes, director):
    game = _party(client, make_tributes(3))
    game = client.post(f"/api/games/{game['id']}/advance").json()
    game = _answer(client, game, _by_kind(game, "event")[0], "fight")
    [escape] = _by_kind(game, "escape")
    assert [o["key"] for o in escape["options"]] == ["accept", "pay", "challenge", "dare"]
    victim_id = escape["participant_id"]
    game = _answer(client, game, escape, "pay")
    victim = next(p for p in game["participants"] if p["id"] == victim_id)
    assert victim["alive"] and victim["shots"] == 1


def test_failed_challenge_kills_and_costs_extra(client, make_tributes, director):
    game = _party(client, make_tributes(3))
    game = client.post(f"/api/games/{game['id']}/advance").json()
    attacker = _by_kind(game, "event")[0]["participant_id"]
    game = _answer(client, game, _by_kind(game, "event")[0], "fight")
    game = _answer(client, game, _by_kind(game, "escape")[0], "challenge")
    [judge] = _by_kind(game, "judge")
    assert "Arm wrestle" in judge["prompt"]
    game = _answer(client, game, judge, "fail")
    victim = next(p for p in game["participants"] if p["id"] == judge["participant_id"])
    killer = next(p for p in game["participants"] if p["id"] == attacker)
    assert not victim["alive"] and victim["death_cause"] == "Stabbed" and killer["kills"] == 1
    assert victim["sips"] == 1 + 2 + 2  # gong + base drink + failure penalty


def test_dare_done_saves_you(client, make_tributes, director):
    game = _party(client, make_tributes(3))
    game = client.post(f"/api/games/{game['id']}/advance").json()
    game = _answer(client, game, _by_kind(game, "event")[0], "fight")
    game = _answer(client, game, _by_kind(game, "escape")[0], "dare")
    judge = _by_kind(game, "judge")[0]
    game = _answer(client, game, judge, "pass")
    assert next(p for p in game["participants"] if p["id"] == judge["participant_id"])["alive"]


def test_drink_limits_and_sober_players(client, make_tributes, director):
    ids = make_tributes(3)
    game = _party(client, ids, max_shots=0, max_sips=2,
                  tributes=[{"tribute_id": ids[0], "sober": True}, {"tribute_id": ids[1]}, {"tribute_id": ids[2]}])
    game = client.post(f"/api/games/{game['id']}/advance").json()
    sober = next(p for p in game["participants"] if p["tribute_id"] == ids[0])
    assert sober["sober"] and sober["sips"] == 0  # the gong sip was non-alcoholic
    # someone pays a shot with max_shots=0 -> converted to 2 sips
    game = _answer(client, game, next(c for c in _by_kind(game, "event") if c["participant_id"] != sober["id"]), "fight")
    escape = _by_kind(game, "escape")[0]
    game = _answer(client, game, escape, "pay")
    payer = next(p for p in game["participants"] if p["id"] == escape["participant_id"])
    drinks = [d for d in client.get(f"/api/games/{game['id']}/drinks").json() if d["participant_id"] == payer["id"]]
    assert payer["shots"] == 0 and drinks[-1]["sips"] == 2
    # sober player, or gong (1 sip) + 2 more > max_sips=2 -> water either way
    assert drinks[-1]["non_alcoholic"] is True


def test_bad_ai_output_is_contained(client, make_tributes, director):
    ids = make_tributes(3)
    director.extra_events = [{"participant_id": 9999, "involves": [], "prompt": "ghost", "options":
                              [{"key": "a", "label": "A"}, {"key": "b", "label": "B"}]}]
    game = _party(client, ids)
    game = client.post(f"/api/games/{game['id']}/advance").json()
    assert len(_by_kind(game, "event")) == 3  # unknown participant ignored, no duplicates


def test_gamemaker_failure_rolls_back_turn(client, make_tributes, director):
    game = _party(client, make_tributes(3))
    director.fail = True
    r = client.post(f"/api/games/{game['id']}/advance")
    assert r.status_code == 502
    assert client.get(f"/api/games/{game['id']}").json()["turn"] == 0
    director.fail = False
    assert client.post(f"/api/games/{game['id']}/advance").json()["turn"] == 1


def test_party_game_reaches_a_winner(client, make_tributes, director):
    game = _party(client, make_tributes(5))
    for _ in range(200):
        if game["status"] == "finished":
            break
        if not game["pending_choices"]:
            game = client.post(f"/api/games/{game['id']}/advance").json()
            continue
        c = game["pending_choices"][0]
        game = _answer(client, game, c, {"event": "fight", "escape": "accept", "judge": "fail"}[c["kind"]])
    assert game["status"] == "finished"
    assert sum(p["alive"] for p in game["participants"]) == 1


def test_last_two_dooming_each_other_still_leaves_a_victor(client, make_tributes, director):
    game = _party(client, make_tributes(2))
    game = client.post(f"/api/games/{game['id']}/advance").json()
    for event in _by_kind(game, "event"):  # both fight -> both doomed
        game = _answer(client, game, event, "fight")
    for escape in _by_kind(game, "escape"):
        game = _answer(client, game, escape, "accept")
    assert game["status"] == "finished"
    assert sum(p["alive"] for p in game["participants"]) == 1


# ---- ClaudeDirector against a fake Anthropic client ---------------------------

class FakeClient:
    def __init__(self, *outputs):
        self.outputs, self.calls = list(outputs), []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=self.outputs.pop(0))])


def test_claude_director_retries_then_clamps():
    bad = {"events": "nope"}
    good = {"narration": None, "drinks": [{"participant_id": None, "sips": 50, "shots": 9, "reason": "x"}],
            "events": [{"participant_id": 1, "involves": [], "prompt": "p",
                        "options": [{"key": "a", "label": "A"}, {"key": "b", "label": "B"}]}]}
    client = FakeClient(bad, good)
    plan = ClaudeDirector("k", "m", client=client).plan_turn({}, language="Ukrainian", pacing="soon")
    assert len(client.calls) == 2 and plan.drinks[0].sips == 5 and plan.drinks[0].shots == 2
    assert "Ukrainian" in client.calls[0]["system"]
    assert client.calls[0]["tool_choice"] == {"type": "tool", "name": "plan_turn"}


def test_claude_director_gives_up_after_two_bad_outputs():
    with pytest.raises(DirectorError):
        ClaudeDirector("k", "m", client=FakeClient({}, {})).plan_turn({}, language="English", pacing="")
