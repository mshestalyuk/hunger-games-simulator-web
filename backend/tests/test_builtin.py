"""Party mode without an AI: the built-in Gamemaker and the content API."""

import random

from sqlalchemy import select

from app.director import BuiltinDirector, get_directors
from app.director.state import build_state
from app.main import app
from app.models import EventTemplate, Game
from app.schemas.content import EventTemplateIn
from app.seed.events import EVENTS


def _party(client, ids, **extra):
    arena_id = next(a["id"] for a in client.get("/api/arenas").json() if a["name"] == "Whispering Pines")
    body = {"name": "Offline", "arena_id": arena_id, "mode": "party", "players_are_adults": True,
            "tributes": [{"tribute_id": t} for t in ids], **extra}
    r = client.post("/api/games", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _answer(client, game, choice, option):
    r = client.post(f"/api/games/{game['id']}/choices/{choice['id']}", json={"option": option})
    assert r.status_code == 200, r.text
    return r.json()


def test_party_works_without_any_api_key(client, make_tributes):
    game = _party(client, make_tributes(4))
    assert game["ai_provider"] == "builtin"  # no keys in tests -> built-in is the default
    game = client.post(f"/api/games/{game['id']}/advance").json()
    events = [c for c in game["pending_choices"] if c["kind"] == "event"]
    assert len(events) == 4
    assert all("Cornucopia" in c["prompt"] for c in events)  # turn 1 is always the bloodbath
    assert all(c["prompt"].count("{") == 0 for c in events)  # placeholders filled in


def test_offline_game_plays_to_a_victor(client, make_tributes):
    game = _party(client, make_tributes(5), target_days=3)
    rng = random.Random(3)
    for _ in range(600):
        if game["status"] == "finished":
            break
        if not game["pending_choices"]:
            game = client.post(f"/api/games/{game['id']}/advance").json()
            continue
        c = game["pending_choices"][0]
        option = rng.choice(c["options"])["key"] if c["kind"] != "escape" else "accept"
        game = _answer(client, game, c, option)
    assert game["status"] == "finished"
    assert sum(p["alive"] for p in game["participants"]) == 1
    feed = [e["text"] for e in client.get(f"/api/games/{game['id']}/events").json()]
    assert any("roll" in t or " vs " in t for t in feed)  # outcomes show the dice


def test_fate_card_offers_a_challenge_and_a_dare_from_the_database(client, make_tributes, session_factory):
    ids = make_tributes(3)
    game = _party(client, ids)
    game = client.post(f"/api/games/{game['id']}/advance").json()
    with session_factory() as s:
        state = build_state(s.get(Game, game["id"]))
    with session_factory() as s:
        d = BuiltinDirector(s, rng=random.Random(0))
        event = next(c for c in game["pending_choices"] if c["kind"] == "event")
        meta = {"template": "cornucopia", "other_id": None, "item": None}
        res = None
        for seed in range(50):  # the sprint fails on some rolls -> an injury fate
            d.rng = random.Random(seed)
            res = d.resolve(state, {"decider_id": event["participant_id"], "meta": meta}, {"key": "sprint"},
                            language="English", pacing="")
            if res.fates:
                break
    fate = res.fates[0]
    assert fate.escape.pay.shots == 1 and fate.escape.dare and fate.escape.challenge.text


def test_requirements_are_respected(session_factory):
    state = {
        "arena": {"name": "Dunes", "terrain": "desert", "features": [], "description": ""},
        "day": 2, "phase": "night", "turn": 4, "target_days": 5,
        "tributes": [{"participant_id": 1, "name": "A", "alive": True, "inventory": [], "thirst": 0, "hunger": 0,
                      "health": 100, "alliance_id": None, "stats": {}, "skills": []}],
    }
    with session_factory() as s:
        d = BuiltinDirector(s)
        by_key = {t.key: t for t in s.scalars(select(EventTemplate))}
        me, alive = state["tributes"][0], state["tributes"]
        assert d._weight(by_key["hunt"], me, alive, state) == 0          # day only + needs a weapon
        assert d._weight(by_key["cave_share"], me, alive, state) == 0    # needs another tribute
        assert d._weight(by_key["thin_ice"], me, alive, state) == 0      # tundra only
        assert d._weight(by_key["river_water"], me, alive, state) == 0   # not thirsty, no water
        assert d._weight(by_key["nightmare"], me, alive, state) > 0
        assert d._weight(by_key["cornucopia"], me, alive, state) == 0    # turn 1 only


def test_every_builtin_event_resolves_every_option(session_factory):
    """Each option of each seeded event, success and failure, turns into a valid Resolution."""
    tributes = [{"participant_id": i, "name": n, "alive": True, "inventory": ["bow"], "thirst": 70, "hunger": 70,
                 "health": 60, "alliance_id": 1, "height_cm": 180, "skills": ["archery"],
                 "stats": dict.fromkeys(["strength", "agility", "intelligence", "charisma", "survival", "stealth"], 5)}
                for i, n in ((1, "Ann"), (2, "Bo"), (3, "Cy"))]
    state = {"arena": {"name": "A", "terrain": "forest", "features": ["river"], "description": ""},
             "day": 6, "phase": "day", "turn": 11, "target_days": 5, "tributes": tributes}
    with session_factory() as s:
        for seed in range(6):
            d = BuiltinDirector(s, rng=random.Random(seed))
            for tpl in s.scalars(select(EventTemplate)):
                for opt in tpl.options:
                    meta = {"template": tpl.key, "other_id": 2 if tpl.other != "none" else None, "item": "bow"}
                    res = d.resolve(state, {"decider_id": 1, "meta": meta}, {"key": opt["key"]},
                                    language="English", pacing="")
                    assert res.outcome and "{" not in res.outcome


def test_seed_events_are_all_valid():
    for e in EVENTS:
        EventTemplateIn.model_validate(e)


# ---- content API ------------------------------------------------------------------

def test_add_toggle_and_delete_your_own_dares(client):
    r = client.post("/api/content/tasks", json={"kind": "dare", "text": "Call Misha 'Your Excellency' all night."})
    assert r.status_code == 201
    task = r.json()
    assert task["custom"] and task["enabled"]
    assert client.patch(f"/api/content/tasks/{task['id']}", json={"enabled": False}).json()["enabled"] is False
    assert client.delete(f"/api/content/tasks/{task['id']}").status_code == 204
    builtin = next(t for t in client.get("/api/content/tasks").json() if not t["custom"])
    assert client.delete(f"/api/content/tasks/{builtin['id']}").status_code == 409


def test_add_your_own_event_and_it_is_validated(client):
    good = {
        "key": "maks_snores", "title": "Snoring", "phase": "night", "other": "any",
        "prompt": "{name}, {other} is snoring loud enough to attract mutts.",
        "options": [
            {"key": "wake", "label": "Wake them", "outcome": {"text": "{other} grumbles.", "drinks": [{"who": "other", "sips": 1}]}},
            {"key": "pillow", "label": "Pillow over their face (gently)", "check": {"stat": "strength", "vs": "other"},
             "success": {"text": "Peace and quiet."}, "failure": {"text": "{other} wakes up furious.", "me": {"health": -10}}},
        ],
    }
    r = client.post("/api/content/events", json=good)
    assert r.status_code == 201 and r.json()["custom"]
    assert client.post("/api/content/events", json=good).status_code == 409  # duplicate key
    bad = {**good, "key": "bad_one", "other": "none"}  # uses {other} without declaring one
    assert client.post("/api/content/events", json=bad).status_code == 422
    bad_stat = {**good, "key": "bad_two"}
    bad_stat["options"] = [good["options"][0], {**good["options"][1], "check": {"stat": "luck", "dc": 10}}]
    assert client.post("/api/content/events", json=bad_stat).status_code == 422


def test_disabling_all_events_gives_a_clear_error(client, make_tributes, session_factory):
    game = _party(client, make_tributes(2))
    with session_factory() as s:
        for t in s.scalars(select(EventTemplate)):
            t.enabled = False
        s.commit()
    r = client.post(f"/api/games/{game['id']}/advance")
    assert r.status_code == 502 and "Events tab" in r.json()["detail"]
