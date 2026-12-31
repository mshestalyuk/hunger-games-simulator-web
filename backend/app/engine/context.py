"""Per-turn context: the toolbox every event uses (rolls, damage, logging, fights)."""

import random
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app import i18n
from app.engine.items import best_weapon, weapon_bonus
from app.engine.skills import SKILLS
from app.models import Arena, ChoiceStatus, Game, GameEvent, Participant


@dataclass
class TurnContext:
    session: Session
    game: Game
    rng: random.Random
    busy: set[int] = field(default_factory=set)  # participant ids already used this turn

    # ---- lookups -----------------------------------------------------------
    @property
    def arena(self) -> Arena:
        return self.game.arena

    @property
    def locale(self) -> str:
        return self.game.locale or "en"

    def t(self, key: str, **kw) -> str:
        """A game text in this game's language (see app/i18n.py)."""
        return i18n.t(self.locale, key, **kw)

    def item(self, key: str) -> str:
        return i18n.item_name(self.locale, key)

    def alive(self) -> list[Participant]:
        return [p for p in self.game.participants if p.alive]

    def get(self, participant_id: int) -> Participant | None:
        return next((p for p in self.game.participants if p.id == participant_id), None)

    @staticmethod
    def n(p: Participant) -> str:
        return p.tribute.name

    @staticmethod
    def allied(a: Participant, b: Participant) -> bool:
        return a.alliance_id is not None and a.alliance_id == b.alliance_id

    def has_skill(self, p: Participant, *skills: str) -> bool:
        return any(s in (p.tribute.skills or []) for s in skills)

    # ---- stats & rolls -----------------------------------------------------
    def stat(self, p: Participant, name: str) -> int:
        value = getattr(p.tribute, name)
        h = p.tribute.height_cm
        if h:
            if name == "strength" and h >= 185:
                value += 1  # reach
            if name == "stealth":
                value += 1 if h <= 160 else (-1 if h >= 190 else 0)
        if p.health < 40 and name in ("strength", "agility"):
            value -= 2  # wounded
        return value

    def check(self, p: Participant, stat: str, difficulty: int, skills: tuple[str, ...] = (), bonus: int = 0) -> bool:
        """d20 + stat + 3 per matching skill + bonus >= difficulty."""
        assert set(skills) <= SKILLS.keys(), f"Unknown skill tag in event: {set(skills) - SKILLS.keys()}"
        skill_bonus = 3 * sum(1 for s in skills if s in (p.tribute.skills or []))
        return self.rng.randint(1, 20) + self.stat(p, stat) + skill_bonus + bonus >= difficulty

    # ---- state changes -----------------------------------------------------
    def log(self, text: str, kind: str, *participants: Participant) -> GameEvent:
        event = GameEvent(game=self.game, turn=self.game.turn, kind=kind, text=text,
                          participant_ids=[p.id for p in participants])
        self.session.add(event)
        return event

    def heal(self, p: Participant, amount: int) -> None:
        p.health = min(100, p.health + amount)

    def damage(self, p: Participant, amount: int, cause: str, killer: Participant | None = None) -> bool:
        """Returns True if the damage killed the participant."""
        if not p.alive:
            return False
        p.health -= amount
        if p.health <= 0:
            self.kill(p, cause, killer)
            return True
        return False

    def kill(self, p: Participant, cause: str, killer: Participant | None = None) -> None:
        if not p.alive:
            return
        p.placement = len(self.alive())
        p.alive = False
        p.health = 0
        p.death_turn = self.game.turn
        p.death_cause = cause
        if killer is not None:
            killer.kills += 1
        for c in self.game.choices:  # a dead tribute can't decide anything
            if c.participant is p and c.status == ChoiceStatus.PENDING:
                c.status = ChoiceStatus.VOID
        self.log(self.t("cannon", name=self.n(p), cause=cause), "death", p)

    def give(self, p: Participant, item: str) -> None:
        p.inventory = [*p.inventory, item]  # reassign so the JSON column is marked dirty

    def take(self, p: Participant, item: str) -> bool:
        if item not in p.inventory:
            return False
        inv = list(p.inventory)
        inv.remove(item)
        p.inventory = inv
        return True

    def next_alliance_id(self) -> int:
        return max((p.alliance_id or 0 for p in self.game.participants), default=0) + 1

    # ---- combat ------------------------------------------------------------
    def fight(self, attacker: Participant, defender: Participant, attacker_bonus: int = 0) -> str:
        def power(p: Participant) -> int:
            return (self.rng.randint(1, 20) + self.stat(p, "strength") + self.stat(p, "agility") // 2
                    + weapon_bonus(p.inventory, p.tribute.skills or []))

        a, d = power(attacker) + attacker_bonus, power(defender)
        winner, loser = (attacker, defender) if a >= d else (defender, attacker)
        weapon = best_weapon(winner.inventory)
        dmg = self.rng.randint(30, 70) + 5 * weapon_bonus(winner.inventory, winner.tribute.skills or [])
        self.damage(winner, self.rng.randint(0, 15), self.t("cause_wounds_after_fight", loser=self.n(loser)))
        how = self.t("fight_with", weapon=self.item(weapon)) if weapon else self.t("fight_bare")
        killed = self.damage(loser, dmg, self.t("cause_killed_by", winner=self.n(winner), how=how), killer=winner)
        key = "fight_win" if killed else "fight_wound"
        return self.t(key, winner=self.n(winner), loser=self.n(loser), how=how)
