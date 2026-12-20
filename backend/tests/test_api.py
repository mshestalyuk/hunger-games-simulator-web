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


def test_tribute_crud_and_photo(client):
    r = client.post("/api/tributes", json={"name": "Maks", "district": 7, "height_cm": 182,
                                           "strength": 8, "skills": ["swimming", "climbing"]})
    assert r.status_code == 201
    tid = r.json()["id"]

    r = client.patch(f"/api/tributes/{tid}", json={"agility": 9})
    assert r.json()["agility"] == 9 and r.json()["strength"] == 8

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
