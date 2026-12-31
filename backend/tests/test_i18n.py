"""Ukrainian game texts: catalog completeness, plurals, Ukrainian bios, a classic game."""

import random
import re

from app import i18n
from app.profiling.base import ProfileInput
from app.profiling.keywords import KeywordProfiler

PH = re.compile(r"{(\w+)}")
CYRILLIC = re.compile(r"[А-Яа-яІіЇїЄєҐґ]")


def test_catalog_has_every_key_in_ukrainian_with_the_same_placeholders():
    en, uk = i18n.MESSAGES["en"], i18n.MESSAGES["uk"]
    assert set(en) == set(uk)
    for key in en:
        assert set(PH.findall(uk[key])) == set(PH.findall(en[key])), key


def test_ukrainian_plurals():
    assert [i18n.plural("uk", n, "sip") for n in (1, 2, 5, 11, 21, 22, 25)] == [
        "1 ковток", "2 ковтки", "5 ковтків", "11 ковтків", "21 ковток", "22 ковтки", "25 ковтків"]
    assert i18n.amount("uk", 2, 1) == "1 шот + 2 ковтки"
    assert i18n.amount("en", 1, 2) == "2 shots + 1 sip"


def test_ukrainian_bios_are_understood():
    p = KeywordProfiler().analyze(ProfileInput(bio="Колишній боксер, сильний і запальний. Не вміє плавати."))
    assert "fighting" in p.skills and "swimming" not in p.skills and p.stats["strength"] >= 7
    assert any("рукопашний бій" in n for n in p.notes)  # notes in Ukrainian for a Ukrainian bio
    p = KeywordProfiler().analyze(ProfileInput(bio="Виросла в селі, полює з луком, дуже тиха."))
    assert {"archery", "hunting", "camouflage"} <= set(p.skills)


# ---- full games in Ukrainian ----------------------------------------------------------

def _make(client, n):
    bios = ["Боксер, сильний і запальний.", "Тиха лучниця з лісу.", "Медсестра, весела й балакуча.",
            "Програміст, розумний, але лінивий.", "Бігун-марафонець і скелелаз.", "Мисливець із Карпат."]
    return [client.post("/api/tributes", json={"name": f"Гравець {i + 1}", "bio": bios[i % len(bios)]}).json()["id"]
            for i in range(n)]


def _play(client, game, rng):
    for _ in range(800):
        if game["status"] == "finished":
            return game
        if not game["pending_choices"]:
            game = client.post(f"/api/games/{game['id']}/advance").json()
            continue
        c = game["pending_choices"][0]
        opt = rng.choice(c["options"])["key"]
        r = client.post(f"/api/games/{game['id']}/choices/{c['id']}", json={"option": opt})
        assert r.status_code == 200, r.text
        game = r.json()
    raise AssertionError("game did not finish")


def _assert_ukrainian_feed(client, game_id):
    feed = [e["text"] for e in client.get(f"/api/games/{game_id}/events").json() if e["text"]]
    assert feed and all("{" not in t for t in feed)
    latin_only = [t for t in feed if not CYRILLIC.search(t) and not re.fullmatch(r"[\W\d]*", t)]
    assert not latin_only, latin_only[:5]
    return feed


def test_ukrainian_classic_game(client):
    ids = _make(client, 6)
    arena_id = client.get("/api/arenas").json()[0]["id"]
    game = client.post("/api/games", json={"name": "Ігри", "arena_id": arena_id, "locale": "uk", "seed": 3,
                                           "tributes": [{"tribute_id": t} for t in ids]}).json()
    game = _play(client, game, random.Random(1))
    _assert_ukrainian_feed(client, game["id"])


def test_english_games_stay_english(client):
    ids = _make(client, 2)
    arena_id = client.get("/api/arenas").json()[0]["id"]
    game = client.post("/api/games", json={"name": "G", "arena_id": arena_id, "tributes": [{"tribute_id": t} for t in ids]}).json()
    assert game["locale"] == "en"
    game = client.post(f"/api/games/{game['id']}/advance").json()
    assert "Cornucopia" in game["pending_choices"][0]["prompt"] if game["pending_choices"] else True
    first = client.get(f"/api/games/{game['id']}/events").json()[0]["text"]
    assert first.startswith("The Games begin")
