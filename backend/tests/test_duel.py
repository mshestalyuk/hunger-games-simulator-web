"""Party mode: duels, drinks, arena events, the content database."""

import random
import re

import pytest
from sqlalchemy import update

from app.engine.duel import duel_damage
from app.models import ArenaEvent, DrinkRule, DuelGame
from app.seed.duels import ARENA_EVENTS, DICE_DUELS, DRINK_RULES, ROOM_GAMES

PH = re.compile(r"{(\w+)}")
CYRILLIC = re.compile(r"[А-Яа-яІіЇїЄєҐґ]")


def _party(client, ids, **extra):
    arena_id = client.get("/api/arenas").json()[0]["id"]
    body = {"name": "Ігри", "arena_id": arena_id, "mode": "party", "locale": "uk", "players_are_adults": True,
            "tributes": [{"tribute_id": t} for t in ids], **extra}
    r = client.post("/api/games", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _step(client, game, option=None):
    """Advance, or answer the pending duel (option, or a random winner)."""
    if game["pending_choices"]:
        c = game["pending_choices"][0]
        opt = option or random.choice([o["key"] for o in c["options"] if o["key"] != "swap"])
        r = client.post(f"/api/games/{game['id']}/choices/{c['id']}", json={"option": opt})
    else:
        r = client.post(f"/api/games/{game['id']}/advance")
    assert r.status_code == 200, r.text
    return r.json()


def _until(client, game, stage_type, limit=40):
    for _ in range(limit):
        if game["stage"] and game["stage"]["type"] == stage_type:
            return game
        if game["pending_choices"] and stage_type != "duel":
            game = _step(client, game)
        elif not game["pending_choices"]:
            game = _step(client, game)
        else:
            raise AssertionError("stuck on a duel")
    raise AssertionError(f"no {stage_type} stage")


def _only(session_factory, kind):
    with session_factory() as s:
        s.execute(update(DuelGame).where(DuelGame.kind != kind).values(enabled=False))
        s.commit()


def _by_id(game):
    return {p["id"]: p for p in game["participants"]}


# ---- the flow -----------------------------------------------------------------------

def test_a_full_duel_game_in_ukrainian(client):
    random.seed(3)
    names = ["Максим", "Оля", "Тарас", "Галина", "Богдан", "Яра"]
    ids = [client.post("/api/tributes", json={"name": n, "bio": "Боксер, сильний і запальний."}).json()["id"] for n in names]
    game = _party(client, ids)
    assert game["stage"] is None and game["plan"]["pace"] == "normal"
    assert {"bio", "age", "height_cm", "stats", "skills"} <= set(game["participants"][0])  # for the parade
    game = _step(client, game)
    assert game["stage"]["type"] == "day" and game["day"] == 1 and game["phase"] == "day"
    seen_types, fought_day1 = set(), set()
    for _ in range(400):
        if game["status"] == "finished":
            break
        game = _step(client, game)
        seen_types.add(game["stage"]["type"])
        if game["stage"]["type"] == "duel" and game["day"] == 1:
            fought_day1 |= {game["stage"]["a"], game["stage"]["b"]}
    assert game["status"] == "finished"
    assert {"day", "duel", "result", "night"} <= seen_types
    assert fought_day1 == {p["id"] for p in game["participants"]}  # everyone fights on day 1
    victor = [p for p in game["participants"] if p["placement"] == 1]
    assert len(victor) == 1 and game["stage"]["over"] and game["stage"]["victor_id"] == victor[0]["id"]
    assert sorted(p["placement"] for p in game["participants"]) == list(range(1, 7))
    feed = [e["text"] for e in client.get(f"/api/games/{game['id']}/events").json()]
    assert all("{" not in t for t in feed)
    assert not [t for t in feed if not CYRILLIC.search(t) and not re.fullmatch(r"[\W\d]*", t)]
    assert feed[1] == "--- День 1 ---" and "--- Ніч 1 ---" in feed
    assert any(t.startswith("Лунає гарматний постріл. Загибель:") for t in feed)
    assert feed[-1].endswith("перемагає в Іграх!")
    record = game["plan"]["record"]
    assert sum(r["w"] for r in record.values()) == sum(r["l"] for r in record.values()) > 5


def test_room_duel_the_room_picks_the_winner(client, make_tributes, session_factory):
    _only(session_factory, "room")
    game = _party(client, make_tributes(4))
    game = _until(client, _step(client, game), "duel")
    st = game["stage"]
    assert st["game"]["kind"] == "room" and st["damage"] == duel_damage(1) == 25 and not st["finale"]
    keys = [o["key"] for o in st["options"]]
    assert keys[:2] == ["a", "b"] and keys[2] == "swap"
    assert st["options"][0]["label"] == f"Перемога: {_by_id(game)[st['a']]['name']}"
    r = client.post(f"/api/games/{game['id']}/advance")
    assert r.status_code == 409  # can't skip an unsettled duel
    game = _step(client, game, "b")
    res = game["stage"]
    assert res["type"] == "result" and res["winner"] == st["b"] and res["loser"] == st["a"]
    loser = _by_id(game)[st["a"]]
    assert loser["health"] == 100 - 25 and res["damage"] == 25 and not res["died"]
    assert loser["sips"] + 3 * loser["shots"] >= 1 and res["drinks"]
    assert game["plan"]["record"][str(st["b"])]["w"] == 1


def test_dice_duel_rolls_stats(client, make_tributes, session_factory):
    _only(session_factory, "dice")
    game = _party(client, make_tributes(4))
    game = _until(client, _step(client, game), "duel")
    st = game["stage"]
    assert st["game"]["kind"] == "dice" and [o["key"] for o in st["options"]][0] == "roll"
    game = _step(client, game, "roll")
    res = game["stage"]
    w, lo = res["rolls"][str(res["winner"])], res["rolls"][str(res["loser"])]
    assert w["total"] > lo["total"] and 1 <= w["die"] <= 20
    assert w["total"] == w["die"] + w["stat"] + w["skill"]
    assert res["damage"] == 25 + (10 if res["crit"] else 0)


def test_swap_changes_the_game_three_times_at_most(client, make_tributes):
    game = _party(client, make_tributes(4))
    game = _until(client, _step(client, game), "duel")
    titles = [game["stage"]["game"]["title"]]
    for _ in range(3):
        game = _step(client, game, "swap")
        assert game["stage"]["type"] == "duel" and game["pending_choices"]
        titles.append(game["stage"]["game"]["title"])
    assert len(set(titles[:2])) == 2  # never the same game again straight away
    assert "swap" not in [o["key"] for o in game["stage"]["options"]]
    c = game["pending_choices"][0]
    assert client.post(f"/api/games/{game['id']}/choices/{c['id']}", json={"option": "swap"}).status_code == 409


def test_the_final_duel_is_sudden_death(client, make_tributes):
    game = _party(client, make_tributes(2))
    game = _until(client, _step(client, game), "duel")
    assert game["stage"]["finale"] and game["stage"]["damage"] is None
    game = _step(client, game, game["stage"]["options"][0]["key"])
    assert game["status"] == "finished" and game["stage"]["died"] and game["stage"]["over"]


def test_arena_events_never_kill(client, make_tributes, session_factory):
    with session_factory() as s:  # only the nastiest event is left
        s.execute(update(ArenaEvent).values(enabled=False))
        s.execute(update(ArenaEvent).where(ArenaEvent.key == "rockfall").values(enabled=True, hp=-30, phase="any"))
        s.commit()
    random.seed(1)
    game = _party(client, make_tributes(3))
    for _ in range(300):
        if game["status"] == "finished":
            break
        game = _step(client, game)
        if game["stage"].get("event"):
            assert game["stage"]["event"]["key"] in ("rockfall",) or game["stage"]["event"]["key"].startswith("hazard:")
    deaths = [e for e in client.get(f"/api/games/{game['id']}/events").json() if e["kind"] == "death"]
    assert all("дуел" in e["text"] for e in deaths)  # every death came from losing a duel


def test_sober_players_and_shot_limit(client, make_tributes, session_factory):
    _only(session_factory, "room")
    with session_factory() as s:
        s.execute(update(DrinkRule).where(DrinkRule.key != "shot").values(enabled=False))
        s.execute(update(DrinkRule).where(DrinkRule.key == "shot").values(min_day=1))
        s.commit()
    ids = make_tributes(2)
    game = _party(client, ids, max_shots=0, tributes=[{"tribute_id": ids[0], "sober": True}, {"tribute_id": ids[1]}])
    game = _until(client, _step(client, game), "duel")
    loser = game["stage"]["a"]
    game = _step(client, game, "b")
    drinks = client.get(f"/api/games/{game['id']}/drinks").json()
    mine = [d for d in drinks if d["participant_id"] == loser]
    penalty = [d for d in mine if d["reason"] == "поразка в дуелі"]  # (a drinking game adds a sip while playing)
    assert len(penalty) == 1 and penalty[0]["shots"] == 0 and penalty[0]["sips"] == 2  # the shot became 2 sips
    p = _by_id(game)[loser]
    if p["sober"]:
        assert all(d["non_alcoholic"] for d in mine) and p["sips"] == 0


def test_party_needs_adults(client, make_tributes):
    ids = make_tributes(2)
    arena_id = client.get("/api/arenas").json()[0]["id"]
    r = client.post("/api/games", json={"name": "P", "arena_id": arena_id, "mode": "party",
                                        "tributes": [{"tribute_id": t} for t in ids]})
    assert r.status_code == 422


def test_falls_back_to_english_content_then_explains(client, make_tributes, session_factory):
    with session_factory() as s:
        s.execute(update(DuelGame).where(DuelGame.lang == "uk").values(enabled=False))
        s.commit()
    game = _party(client, make_tributes(2))
    game = _until(client, _step(client, game), "duel")
    assert not CYRILLIC.search(game["stage"]["game"]["title"])  # English game, Ukrainian frame
    with session_factory() as s:
        s.execute(update(DuelGame).values(enabled=False))
        s.commit()
    game2 = _step(client, _party(client, make_tributes(2)))
    r = client.post(f"/api/games/{game2['id']}/advance")
    assert r.status_code == 409 and "Дуелі" in r.json()["detail"]


@pytest.mark.parametrize("pace,day,expected", [("normal", 1, 25), ("normal", 3, 45), ("normal", 9, 65),
                                               ("short", 1, 35), ("long", 1, 19)])
def test_damage_grows_each_day(pace, day, expected):
    assert duel_damage(day, pace) == expected


# ---- the content database -------------------------------------------------------------

@pytest.mark.parametrize("rows,fields", [
    (ROOM_GAMES + DICE_DUELS, ("title", "text", "win_text")),
    (DRINK_RULES, ("title", "note")),
    (ARENA_EVENTS, ("title", "text")),
])
def test_content_exists_in_both_languages(rows, fields):
    by_key: dict[str, dict] = {}
    for r in rows:
        by_key.setdefault(r["key"], {})[r["lang"]] = r
    for key, langs in by_key.items():
        assert set(langs) == {"uk", "en"}, key
        uk, en = langs["uk"], langs["en"]
        assert {k: v for k, v in uk.items() if k not in fields + ("lang",)} == \
               {k: v for k, v in en.items() if k not in fields + ("lang",)}, key
        for f in fields:
            assert (uk.get(f) is None) == (en.get(f) is None), (key, f)
            if uk.get(f):
                assert CYRILLIC.search(uk[f]) and not CYRILLIC.search(en[f]), (key, f)
                assert set(PH.findall(uk[f])) == set(PH.findall(en[f])), (key, f)


def test_content_is_big_enough():
    assert len(ROOM_GAMES) // 2 >= 60 and len(DICE_DUELS) // 2 >= 20
    assert len(DRINK_RULES) // 2 >= 20 and len(ARENA_EVENTS) // 2 >= 40
    cats = {r["category"] for r in ROOM_GAMES}
    assert cats == {"physical", "mind", "social", "luck", "drinking", "talent"}


def test_content_api(client):
    uk = client.get("/api/content/duel-games?lang=uk").json()
    en = client.get("/api/content/duel-games?lang=en").json()
    assert len(uk) == len(en) == (len(ROOM_GAMES) + len(DICE_DUELS)) // 2 and all(g["lang"] == "uk" for g in uk)
    assert len(client.get("/api/content/drink-rules?lang=uk").json()) == len(DRINK_RULES) // 2
    assert len(client.get("/api/content/arena-events?lang=en").json()) == len(ARENA_EVENTS) // 2

    mine = {"key": "misha_title", "lang": "uk", "kind": "room", "category": "social", "title": "Ваша світлість",
            "text": "Хто довше називатиме Мішу «Ваша світлість», не засміявшись."}
    r = client.post("/api/content/duel-games", json=mine)
    assert r.status_code == 201 and r.json()["custom"]
    assert client.post("/api/content/duel-games", json=mine).status_code == 409
    row_id = r.json()["id"]
    assert client.patch(f"/api/content/duel-games/{row_id}", json={"enabled": False}).json()["enabled"] is False
    assert client.delete(f"/api/content/duel-games/{row_id}").status_code == 204
    assert client.delete(f"/api/content/duel-games/{uk[0]['id']}").status_code == 409  # built-in

    bad = {**mine, "key": "bad", "text": "{winner} wins"}
    assert client.post("/api/content/duel-games", json=bad).status_code == 422
    ev = {"key": "misha_toast", "lang": "uk", "title": "Тост за Мішу", "text": "Усі п'ють за Мішу.", "target": "alive", "sips": 1}
    assert client.post("/api/content/arena-events", json=ev).status_code == 201
    assert client.post("/api/content/arena-events", json={**ev, "key": "x", "target": "random"}).status_code == 422  # no {name}
    rule = {"key": "misha_rule", "lang": "uk", "title": "Мішин рахунок", "loser_sips": 2}
    assert client.post("/api/content/drink-rules", json=rule).status_code == 201
