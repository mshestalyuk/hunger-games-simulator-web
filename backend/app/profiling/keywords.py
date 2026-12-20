"""Offline profiler: turns bio keywords into stats and skills.

Fast, free and deterministic, but English-only and literal. Add rules to RULES to
teach it new words. Simple negation is handled: "can't swim" lowers instead of raises.
"""

import hashlib
import re

from app.models.tribute import STATS
from app.profiling.base import Profile, ProfileInput

# (regex matched at word start, stat deltas, skills)
RULES: list[tuple[str, dict[str, int], list[str]]] = [
    (r"archer|bows?\b|arrows?\b", {"agility": 1}, ["archery"]),
    (r"hunt", {"survival": 1}, ["hunting", "tracking"]),
    (r"swim|diver|diving|lifeguard", {"agility": 1}, ["swimming"]),
    (r"climb|parkour|gymnast|acrobat", {"agility": 2}, ["climbing"]),
    (r"run|sprint|marathon|athlet|footbal|soccer", {"agility": 2}, ["running"]),
    (r"box|wrestl|martial|karate|judo|mma\b|fighter|fights?\b|brawl|soldier|army|military", {"strength": 2}, ["fighting"]),
    (r"strong|gym\b|lift|bodybuild|construction|farm|blacksmith|lumberjack", {"strength": 2}, []),
    (r"knife|knives|butcher|chef\b", {"agility": 1}, ["knives"]),
    (r"spear|javelin|fisherm|fishing", {}, ["spear"]),
    (r"doctor|nurse|medic|paramedic|first aid|pharmac|vet\b|veterinar", {"intelligence": 1}, ["medicine"]),
    (r"botan|garden|herb|plants?\b|mushroom", {"intelligence": 1}, ["botany", "foraging"]),
    (r"forest|camp|hik(e|ing)|scout|outdoor|wilderness|village|survivalist|survive", {"survival": 2}, ["foraging"]),
    (r"trap|snare", {"survival": 1}, ["trapping"]),
    (r"tracker|tracking|orienteer|navigat|sailor|pilot|maps?\b", {"intelligence": 1}, ["navigation", "tracking"]),
    (r"cold\b|north|siberia|winter|ski|snow|ice\b|frost", {"survival": 1}, ["cold_resistance"]),
    (r"shy|quiet|introvert|sneak|thie[fv]|stealth|hid(e|ing)|unnoticed|silent", {"stealth": 2, "charisma": -1}, ["camouflage"]),
    (r"smart|clever|genius|engineer|programm|develop|scien|math|chess|physic|reads?\b|books?\b", {"intelligence": 2}, []),
    (r"charm|charism|friendly|funny|leader|popular|talkativ|sales|actor|politic|negotiat|teacher|lawyer|persua",
     {"charisma": 2}, ["persuasion"]),
    (r"brave|fearless|tough", {"strength": 1}, []),
    (r"lazy|couch|gamer\b|sleeps? a lot", {"agility": -1, "strength": -1}, []),
    (r"weak\b|sick\b|ill\b|fragile|injur|disab", {"strength": -2}, []),
    (r"clumsy", {"agility": -2, "stealth": -1}, []),
    (r"loud|arrogant|rude|aggressive|angry|hot-tempered", {"charisma": -1, "stealth": -1}, []),
]
_COMPILED = [(re.compile(rf"\b(?:{p})", re.IGNORECASE), d, s) for p, d, s in RULES]
_NEGATION = re.compile(r"(\bnot|n't|\bnever|\bno|\bcannot|\bwithout)\W+(\w+\W+){0,3}$", re.IGNORECASE)


def _age_adjust(age: int | None) -> tuple[dict[str, int], str | None]:
    if age is None:
        return {}, None
    if age <= 10:
        return {"strength": -3, "agility": -1, "stealth": 2, "charisma": 1}, "young child: weaker, easy to overlook"
    if age <= 14:
        return {"strength": -1, "stealth": 1}, "young: a bit weaker, easier to overlook"
    if age <= 35:
        return {}, None
    if age <= 55:
        return {"agility": -1, "intelligence": 1}, "older: slower, more experienced"
    return {"strength": -2, "agility": -2, "intelligence": 1, "survival": 1}, "elderly: frail, but wise"


class KeywordProfiler:
    def analyze(self, data: ProfileInput) -> Profile:
        bio = data.bio or ""
        stats = {s: 5 for s in STATS}
        skills: list[str] = []
        notes: list[str] = []

        for regex, deltas, rule_skills in _COMPILED:
            match = regex.search(bio)
            if not match:
                continue
            negated = bool(_NEGATION.search(bio[max(0, match.start() - 30):match.start()]))
            word = match.group(0).lower()
            sign = -1 if negated else 1
            for stat, delta in deltas.items():
                stats[stat] += sign * delta
            if negated:
                # "can't swim" -> no skill, and a small penalty to the matching stat
                if not deltas and rule_skills:
                    stats["agility"] -= 1
                notes.append(f"not '{word}…': no {', '.join(rule_skills) or 'bonus'}")
                continue
            skills.extend(rule_skills)
            change = ", ".join(f"{'+' if d > 0 else ''}{d} {s}" for s, d in deltas.items())
            notes.append(f"'{word}…' → {', '.join(filter(None, [', '.join(rule_skills), change]))}")

        deltas, note = _age_adjust(data.age)
        for stat, delta in deltas.items():
            stats[stat] += delta
        if note:
            notes.append(f"age {data.age}: {note}")

        # Small personality variation so similar bios don't produce identical tributes.
        # Seeded by the bio text, so the same bio always gives the same result.
        digest = hashlib.sha256(bio.encode()).digest()
        for i in range(2):
            stats[STATS[digest[i] % len(STATS)]] += 1 if digest[i + 2] % 2 else -1

        return Profile(stats=stats, skills=skills, source="keywords", notes=notes).normalized()
