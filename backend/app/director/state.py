"""Serializes a game into the compact JSON the Gamemaker reads."""

from app.models import STATS, Game

RECENT_LOG_LINES = 30
BIO_CHARS = 400


def pacing_hint(game: Game) -> str:
    alive = sum(p.alive for p in game.participants)
    turns_left = max(1, game.target_days * 2 - game.turn + 1)
    per_turn = max(0, round((alive - 1) / turns_left, 1))
    if game.day >= game.target_days:
        return (f"Day {game.day}, the planned finale is here. {alive} tributes left: force confrontations, "
                "the arena should close in.")
    return (f"Day {game.day} of ~{game.target_days} planned. {alive} tributes left: aim for about {per_turn} "
            "fates (deaths/injuries) per phase across the arena, more as the end nears.")


def build_state(game: Game) -> dict:
    a = game.arena
    return {
        "arena": {
            "name": a.name, "description": a.description, "terrain": a.terrain, "climate": a.climate,
            "water_availability": a.water_availability, "water_safety": a.water_safety,
            "food_availability": a.food_availability, "hazards": a.hazards, "features": a.features,
        },
        "day": game.day, "phase": game.phase, "turn": game.turn, "target_days": game.target_days,
        "locale": game.locale or "en",
        "drink_limits": {"max_shots_per_player": game.max_shots, "max_sips_per_player": game.max_sips},
        "tributes": [
            {
                "participant_id": p.id, "name": p.name, "alive": p.alive,
                "age": p.tribute.age, "gender": p.tribute.gender, "height_cm": p.tribute.height_cm,
                "bio": (p.tribute.bio or "")[:BIO_CHARS],
                "stats": {s: getattr(p.tribute, s) for s in STATS}, "skills": p.tribute.skills,
                "health": p.health, "hunger": p.hunger, "thirst": p.thirst, "inventory": p.inventory,
                "alliance_id": p.alliance_id, "kills": p.kills, "death_cause": p.death_cause,
                "drinks_so_far": {"sips": p.sips, "shots": p.shots},
            }
            for p in game.participants
        ],
        "recent_log": [e.text for e in game.events if e.text][-RECENT_LOG_LINES:],
    }
