from app.engine.simulation import MAX_TURNS


def _new_game(client, tribute_ids, human=(), seed=42, arena_name="Whispering Pines"):
    arena = next(a for a in client.get("/api/arenas").json() if a["name"] == arena_name)
    body = {
        "name": "Test Games",
        "arena_id": arena["id"],
        "seed": seed,
        "tributes": [{"tribute_id": t, "controller": "human" if t in human else "bot"} for t in tribute_ids],
    }
    r = client.post("/api/games", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_arenas_seeded(client):
    arenas = client.get("/api/arenas").json()
    assert len(arenas) == 6
    assert all(a["hazards"] for a in arenas)


def test_tribute_stats_come_from_bio(client):
    r = client.post("/api/tributes", json={"name": "Maks", "age": 35, "height_cm": 182,
                                           "bio": "Former competitive swimmer and rock climber. Very strong."})
    assert r.status_code == 201, r.text
    t = r.json()
    assert {"swimming", "climbing"} <= set(t["skills"])
    assert t["strength"] > 5 and t["profile_source"] == "keywords" and t["profile_notes"]
    assert "district" not in t

    # changing the bio regenerates the profile
    t = client.patch(f"/api/tributes/{t['id']}", json={"bio": "Shy librarian who reads books all day."}).json()
    assert "swimming" not in t["skills"] and "camouflage" in t["skills"] and t["intelligence"] > 5

    # renaming does not
    before = {k: t[k] for k in ("strength", "agility", "skills")}
    t = client.patch(f"/api/tributes/{t['id']}", json={"name": "Maksym"}).json()
    assert {k: t[k] for k in before} == before

    # stats can't be set by hand
    t = client.patch(f"/api/tributes/{t['id']}", json={"strength": 10}).json()
    assert t["strength"] == before["strength"]


def test_no_age_limit_and_bio_required(client):
    for age in (5, 40, 90):
        assert client.post("/api/tributes", json={"name": "X", "age": age, "bio": "Just a person."}).status_code == 201
    assert client.post("/api/tributes", json={"name": "No bio"}).status_code == 422


def test_pre_migration_tribute_without_bio_is_readable(client, session_factory):
    from app.models import Tribute

    with session_factory() as s:  # what migration 0002 leaves behind for old rows
        s.add(Tribute(name="Old", bio="", strength=7, agility=5, intelligence=5, charisma=5,
                      survival=5, stealth=5, skills=[], profile_notes=[]))
        s.commit()
    [t] = client.get("/api/tributes").json()
    assert t["profile_source"] is None and t["strength"] == 7


def test_profile_preview_saves_nothing(client):
    r = client.post("/api/tributes/profile-preview", json={"bio": "Expert archer and hunter.", "age": 17})
    assert r.status_code == 200 and "archery" in r.json()["skills"]
    assert client.get("/api/tributes").json() == []


def test_game_max_12_tributes(client, make_tributes):
    ids = make_tributes(13)
    arena_id = client.get("/api/arenas").json()[0]["id"]
    body = {"name": "Too many", "arena_id": arena_id, "tributes": [{"tribute_id": t} for t in ids]}
    assert client.post("/api/games", json=body).status_code == 422
    body["tributes"] = body["tributes"][:12]
    assert client.post("/api/games", json=body).status_code == 201


def test_tribute_photo(client):
    tid = client.post("/api/tributes", json={"name": "Maks", "bio": "Swimmer."}).json()["id"]

    r = client.post(f"/api/tributes/{tid}/photo", files={"file": ("me.png", b"\x89PNG fake", "image/png")})
    assert r.status_code == 200
    photo_url = r.json()["photo_url"]
    assert photo_url.startswith("/uploads/") and client.get(photo_url).status_code == 200

    r = client.post(f"/api/tributes/{tid}/photo", files={"file": ("x.txt", b"hi", "text/plain")})
    assert r.status_code == 415

    assert client.post("/api/tributes", json={"name": "Bad", "strength": 11}).status_code == 422


def test_bot_game_runs_to_the_end(client, make_tributes):
    ids = make_tributes(12)
    game = _new_game(client, ids)
    for _ in range(MAX_TURNS):
        game = client.post(f"/api/games/{game['id']}/advance").json()
        if game["status"] == "finished":
            break
    assert game["status"] == "finished"
    alive = [p for p in game["participants"] if p["alive"]]
    assert len(alive) <= 1
    placements = sorted(p["placement"] for p in game["participants"] if p["placement"])
    assert placements[-1] == 12  # first to die
    assert client.post(f"/api/games/{game['id']}/advance").status_code == 409


def test_human_choice_blocks_until_answered(client, make_tributes):
    ids = make_tributes(6)
    game = _new_game(client, ids, human={ids[0]})

    game = client.post(f"/api/games/{game['id']}/advance").json()
    assert game["status"] == "awaiting_choices"
    [choice] = game["pending_choices"]
    assert choice["event_key"] == "cornucopia"
    assert {o["key"] for o in choice["options"]} == {"run", "grab_nearby", "flee"}

    # can't advance while a human is deciding
    assert client.post(f"/api/games/{game['id']}/advance").status_code == 409
    # invalid option is rejected
    r = client.post(f"/api/games/{game['id']}/choices/{choice['id']}", json={"option": "fly"})
    assert r.status_code == 409

    game = client.post(f"/api/games/{game['id']}/choices/{choice['id']}", json={"option": "flee"}).json()
    assert game["status"] in ("in_progress", "finished")
    history = client.get(f"/api/games/{game['id']}/choices").json()
    mine = next(c for c in history if c["id"] == choice["id"])
    assert mine["decided_by"] == "human" and mine["outcome"]
    # bots decided too, and were recorded
    assert any(c["decided_by"] == "bot" for c in history)


def test_same_seed_same_story(client, make_tributes):
    ids = make_tributes(8)
    logs = []
    for _ in range(2):
        game = _new_game(client, ids, seed=1234)
        for _ in range(6):
            client.post(f"/api/games/{game['id']}/advance")
        logs.append([e["text"] for e in client.get(f"/api/games/{game['id']}/events").json()])
    assert logs[0] == logs[1]


def test_tribute_in_game_cannot_be_deleted(client, make_tributes):
    ids = make_tributes(2)
    _new_game(client, ids)
    assert client.delete(f"/api/tributes/{ids[0]}").status_code == 409


# ---- cleaning up ---------------------------------------------------------------------

def _game(client, ids, mode="classic"):
    arena_id = client.get("/api/arenas").json()[0]["id"]
    body = {"name": "G", "arena_id": arena_id, "mode": mode, "players_are_adults": True,
            "tributes": [{"tribute_id": t} for t in ids]}
    g = client.post("/api/games", json=body).json()
    client.post(f"/api/games/{g['id']}/advance")
    return g["id"]


def test_delete_tribute_with_its_games(client, make_tributes):
    ids = make_tributes(3)
    played = _game(client, ids[:2], mode="party")
    other = _game(client, [ids[1], ids[2]])
    r = client.delete(f"/api/tributes/{ids[0]}")
    assert r.status_code == 409 and "1 game" in r.json()["detail"]
    assert client.delete(f"/api/tributes/{ids[0]}?with_games=true").status_code == 204
    assert client.get(f"/api/games/{played}").status_code == 404  # its game is gone, feed and drinks too
    assert client.get(f"/api/games/{other}").status_code == 200  # games without it stay
    assert len(client.get("/api/tributes").json()) == 2


def test_clear_everything_and_bulk_add(client, make_tributes):
    ids = make_tributes(4)
    _game(client, ids, mode="party")
    _game(client, ids[:2])
    assert client.delete("/api/tributes").status_code == 409
    assert client.delete("/api/tributes?with_games=true").json() == {"tributes": 4, "games": 2}
    assert client.get("/api/tributes").json() == [] and client.get("/api/games").json() == []
    assert len(client.get("/api/content/duel-games?lang=uk").json()) > 50  # content is untouched

    r = client.post("/api/tributes/bulk", json={"tributes": [
        {"name": "Оля", "age": 27, "height_cm": 165, "bio": "Тиха лучниця з Карпат."},
        {"name": "Тарас", "bio": "Колишній боксер, сильний і запальний."}]})
    assert r.status_code == 201 and [t["name"] for t in r.json()] == ["Оля", "Тарас"]
    assert "archery" in r.json()[0]["skills"] and "fighting" in r.json()[1]["skills"]
    bad = client.post("/api/tributes/bulk", json={"tributes": [{"name": "X", "bio": "ok"}, {"name": "", "bio": "no"}]})
    assert bad.status_code == 422 and len(client.get("/api/tributes").json()) == 2  # all or nothing


def test_delete_games(client, make_tributes):
    ids = make_tributes(2)
    a, b = _game(client, ids), _game(client, ids, mode="party")
    assert client.delete(f"/api/games/{a}").status_code == 204
    assert [g["id"] for g in client.get("/api/games").json()] == [b]
    assert client.delete("/api/games").json() == {"games": 1}
    assert client.delete(f"/api/tributes/{ids[0]}").status_code == 204  # no games left, plain delete works
