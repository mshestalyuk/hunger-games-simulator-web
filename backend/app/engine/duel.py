"""Party mode: duels. One duel at a time, everyone watches.

Each press of "Next" (advance_duel) moves the game one step and sets game.stage, which is
what the screen shows:

  day      a new day begins (sometimes with an arena event or a hazard)
  duel     two tributes, a game and the stakes; waits for a winner (room game) or a roll (dice)
  result   who won, the damage, the drinks; the loser may die
  arena    an arena event between duels: a toast, a sponsor gift, a rule for the room
  night    the day's fallen, a toast to them, sometimes a night event
  victory  one tribute is left

During a day every living tribute fights once (with an odd number, someone fights twice).
The loser of a duel loses HP (more each day) and drinks; at 0 HP they die. When two are
left, the final duel is sudden death. Only duels kill: arena events can hurt, never below 1 HP.
"""

import random
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import i18n
from app.engine.context import TurnContext
from app.engine.hazards import HAZARDS
from app.engine.simulation import GameError, _update_status
from app.models import ArenaEvent, Choice, ChoiceStatus, Drink, DrinkRule, DuelGame, Game, GameStatus, Participant

PACES = {"short": 1.4, "normal": 1.0, "long": 0.75}  # damage multiplier
ARENA_EVENT_CHANCE = 0.3  # between two duels
DAY_EVENT_CHANCE = 0.6
HAZARD_CHANCE = 0.2  # at dawn, if the arena has hazards
NIGHT_EVENT_CHANCE = 0.7
ROOM_SHARE = 0.6  # room games vs dice duels
MAX_SWAPS = 3
RECENT = 20


def duel_damage(day: int, pace: str = "normal") -> int:
    """HP the loser of a duel loses: 25 on day 1, +10 a day, capped at 65."""
    return round(min(65, 25 + 10 * (max(1, day) - 1)) * PACES.get(pace, 1.0))


# ---- public API -------------------------------------------------------------------

def advance_duel(session: Session, game: Game, rng: random.Random | None = None) -> None:
    if game.status == GameStatus.FINISHED:
        raise GameError("The game is over.")
    if game.status == GameStatus.AWAITING_CHOICES:
        raise GameError("Settle the duel first: who won?")
    game.turn += 1
    s = _Step(session, game, rng or random.Random())
    plan = s.plan
    if plan.get("phase", "night") == "night":
        s.start_day()
    elif s.waiting() and plan.get("since_duel") == "result" and s.rng.random() < ARENA_EVENT_CHANCE \
            and s.arena_stage():
        pass
    elif s.waiting():
        s.new_duel()
    else:
        s.night()
    s.finish()


def resolve_duel(session: Session, game: Game, choice_id: int, option: str, rng: random.Random | None = None) -> None:
    choice = next((c for c in game.choices if c.id == choice_id), None)
    if choice is None:
        raise GameError("Choice not found.")
    if choice.status != ChoiceStatus.PENDING:
        raise GameError(f"Choice is already {choice.status}.")
    if option not in {o["key"] for o in choice.options}:
        raise GameError(f"Invalid option '{option}'.")
    s = _Step(session, game, rng or random.Random())
    if option == "swap":
        s.swap(choice)
    else:
        s.settle(choice, option)
    s.finish()


# ---- content ----------------------------------------------------------------------

@dataclass
class _Content:
    games: list[DuelGame]
    rules: list[DrinkRule]
    events: list[ArenaEvent]


def _load(session: Session, game: Game) -> _Content:
    """Enabled content in the game's language; a table with nothing enabled falls back to English."""
    def rows(model):
        q = select(model).where(model.enabled.is_(True))
        found = session.scalars(q.where(model.lang == game.locale)).all()
        return found or session.scalars(q.where(model.lang == "en")).all()

    terrain = game.arena.terrain
    games = [g for g in rows(DuelGame) if not g.terrains or terrain in g.terrains]
    events = [e for e in rows(ArenaEvent) if not e.terrains or terrain in e.terrains]
    return _Content(games, list(rows(DrinkRule)), events)


def _weighted[T](rng: random.Random, items: list[T]) -> T | None:
    return rng.choices(items, weights=[max(1, i.weight) for i in items])[0] if items else None


# ---- one step ---------------------------------------------------------------------

class _Step:
    def __init__(self, session: Session, game: Game, rng: random.Random):
        self.session, self.game, self.rng = session, game, rng
        self.ctx = TurnContext(session, game, rng)
        self.plan = dict(game.plan or {})
        self._content: _Content | None = None

    @property
    def content(self) -> _Content:
        if self._content is None:
            self._content = _load(self.session, self.game)
        return self._content

    def t(self, key: str, **kw) -> str:
        return self.ctx.t(key, **kw)

    def finish(self) -> None:
        _update_status(self.ctx)
        if self.game.status == GameStatus.FINISHED:
            victor = next((p for p in self.game.participants if p.placement == 1), None)
            self.game.stage = {**(self.game.stage or {}), "victor_id": victor.id if victor else None, "over": True}
        self.game.plan = self.plan  # reassign so the JSON columns are marked dirty
        self.session.flush()

    # ---- records --------------------------------------------------------------
    def record(self, p: Participant) -> dict:
        return self.plan.setdefault("record", {}).setdefault(str(p.id), {"w": 0, "l": 0})

    def remember(self, key: str, value: str, size: int = RECENT) -> None:
        self.plan[key] = [*self.plan.get(key, []), value][-size:]

    def waiting(self) -> list[Participant]:
        fought = set(self.plan.get("fought", []))
        return [p for p in self.ctx.alive() if p.id not in fought]

    # ---- day and night ----------------------------------------------------------
    def start_day(self) -> None:
        self.plan.update(day=self.plan.get("day", 0) + 1, phase="day", fought=[], fallen_today=[], since_duel="day")
        self.header()
        stage = {"type": "day", "day": self.plan["day"], "event": None,
                 "damage": duel_damage(self.plan["day"], self.plan.get("pace", "normal"))}
        hazards = [h for h in self.game.arena.hazards if h in HAZARDS]
        if self.plan["day"] > 1 and hazards and self.rng.random() < HAZARD_CHANCE:
            stage["event"] = self.hazard(self.rng.choice(hazards))
        elif self.rng.random() < DAY_EVENT_CHANCE:
            stage["event"] = self.arena_event("day")
        self.game.stage = stage

    def night(self) -> None:
        self.plan.update(phase="night", since_duel="night")
        self.header()
        fallen = [p for p in (self.ctx.get(i) for i in self.plan.get("fallen_today", [])) if p]
        lines = []
        if fallen:
            lines.append(self.ctx.log(self.t("night_fallen", names=", ".join(p.name for p in fallen)), "narration").text)
            lines += self.drink_all(1, self.t("toast_fallen"), self.game.participants, who="all")
        else:
            lines.append(self.ctx.log(self.t("night_none"), "narration").text)
        event = self.arena_event("night") if self.rng.random() < NIGHT_EVENT_CHANCE else None
        self.game.stage = {"type": "night", "day": self.plan.get("day", 0), "fallen": [p.id for p in fallen],
                           "lines": lines, "event": event}

    def header(self) -> None:
        self.game.plan = self.plan  # game.day / game.phase read the plan
        self.ctx.log(self.t("phase_header", phase=self.t(f"phase.{self.plan['phase']}"), day=self.plan["day"]), "system")

    def arena_stage(self) -> bool:
        event = self.arena_event("day")
        if event is None:
            return False
        self.plan["since_duel"] = "arena"
        self.game.stage = {"type": "arena", "day": self.plan.get("day", 0), "event": event}
        return True

    # ---- duels ------------------------------------------------------------------
    def new_duel(self) -> None:
        waiting = self.waiting()
        alive = self.ctx.alive()
        a = self.rng.choice(waiting)
        rest = [p for p in waiting if p is not a]
        # an odd tribute out fights someone who already fought today
        b = self.rng.choice(rest or [p for p in alive if p is not a])
        if self.rng.random() < 0.5:
            a, b = b, a
        finale = len(alive) == 2
        duel_game = self.pick_game()
        rule = self.pick_rule()
        damage = None if finale else duel_damage(self.plan.get("day", 1), self.plan.get("pace", "normal"))
        context = {"b_id": b.id, "finale": finale, "damage": damage, "rule": rule, "swaps": 0}
        choice = Choice(game=self.game, participant=a, turn=self.game.turn, kind="duel", event_key=duel_game.key,
                        prompt=duel_game.title, options=[], context=context, status=ChoiceStatus.PENDING)
        self.session.add(choice)
        self.set_game(choice, duel_game)
        self.plan["fought"] = [*self.plan.get("fought", []), a.id, b.id]
        self.plan["since_duel"] = "duel"
        header = "duel_header_finale" if finale else "duel_header"
        self.ctx.log(self.t(header, a=a.name, b=b.name, game=duel_game.title), "duel", a, b)
        self.session.flush()  # the stage needs the choice id
        self.game.stage = self.duel_stage(choice)

    def set_game(self, choice: Choice, g: DuelGame) -> None:
        a, b = choice.participant, self.ctx.get(choice.context["b_id"])
        names = {"a": a.name, "b": b.name}
        choice.event_key = g.key
        choice.prompt = g.title
        choice.context = {**choice.context, "game": {
            "id": g.id, "key": g.key, "kind": g.kind, "category": g.category, "title": g.title,
            "text": i18n.fmt(g.text, **names), "win_text": g.win_text, "stat": g.stat, "skills": list(g.skills or []),
            "both_sips": g.both_sips}}
        if g.kind == "room":
            options = [{"key": "a", "label": self.t("duel_btn_won", name=a.name)},
                       {"key": "b", "label": self.t("duel_btn_won", name=b.name)}]
        else:
            options = [{"key": "roll", "label": self.t("duel_btn_roll")}]
        if choice.context["swaps"] < MAX_SWAPS and len(self.content.games) > 1:
            options.append({"key": "swap", "label": self.t("duel_btn_swap"), "secondary": True})
        choice.options = options
        self.remember("recent_games", g.key)

    def duel_stage(self, choice: Choice) -> dict:
        c = choice.context
        return {"type": "duel", "day": self.plan.get("day", 0), "choice_id": choice.id,
                "a": choice.participant_id, "b": c["b_id"], "finale": c["finale"], "damage": c["damage"],
                "game": c["game"], "rule": c["rule"], "options": choice.options,
                "swaps_left": MAX_SWAPS - c.get("swaps", 0)}

    def pick_game(self, exclude: str | None = None) -> DuelGame:
        day = self.plan.get("day", 1)
        pool = [g for g in self.content.games if g.min_day <= day and g.key != exclude]
        if not pool:
            pool = [g for g in self.content.games if g.key != exclude] or self.content.games
        if not pool:
            raise GameError(self.t("no_duel_games"))
        recent = set(self.plan.get("recent_games", [])[-max(1, len(pool) // 2):])
        fresh = [g for g in pool if g.key not in recent] or pool
        last_cat = self.plan.get("last_category")
        varied = [g for g in fresh if g.category != last_cat] or fresh
        kind = "room" if self.rng.random() < ROOM_SHARE else "dice"
        picked = _weighted(self.rng, [g for g in varied if g.kind == kind] or varied)
        self.plan["last_category"] = picked.category
        return picked

    def pick_rule(self) -> dict:
        day = self.plan.get("day", 1)
        rules = [r for r in self.content.rules if r.min_day <= day] or self.content.rules
        r = _weighted(self.rng, rules)
        if r is None:
            return {"title": self.t("default_rule"), "note": None, "loser_sips": 2, "loser_shots": 0,
                    "winner_sips": 0, "others_sips": 0, "give_sips": 0}
        return {"title": r.title, "note": r.note, "loser_sips": r.loser_sips, "loser_shots": r.loser_shots,
                "winner_sips": r.winner_sips, "others_sips": r.others_sips, "give_sips": r.give_sips}

    def swap(self, choice: Choice) -> None:
        if choice.context.get("swaps", 0) >= MAX_SWAPS:
            raise GameError("No more swaps for this duel.")
        choice.context = {**choice.context, "swaps": choice.context.get("swaps", 0) + 1}
        g = self.pick_game(exclude=choice.event_key)
        self.set_game(choice, g)
        self.ctx.log(self.t("duel_swapped", game=g.title), "system")
        self.game.stage = self.duel_stage(choice)

    def settle(self, choice: Choice, option: str) -> None:
        c = choice.context
        a, b = choice.participant, self.ctx.get(c["b_id"])
        g = c["game"]
        rolls = None
        crit = False
        if g["kind"] == "dice":
            winner, loser, rolls = self.roll(a, b, g)
            crit = rolls[str(winner.id)]["die"] == 20
            text = i18n.fmt(g["win_text"] or "", winner=winner.name, loser=loser.name)
            stat = i18n.stat_name(self.ctx.locale, g["stat"])
            text += " " + self.t("duel_rolls", stat=stat, winner=winner.name, loser=loser.name,
                                 wt=rolls[str(winner.id)]["total"], lt=rolls[str(loser.id)]["total"])
        else:
            winner, loser = (a, b) if option == "a" else (b, a)
            text = self.t("duel_room_win", winner=winner.name, game=g["title"])
        if crit:
            text += " " + self.t("duel_crit")
        self.ctx.log(text, "duel_result", winner, loser)
        self.record(winner)["w"] += 1
        self.record(loser)["l"] += 1
        self.plan["last_duel"] = {"winner": winner.id, "loser": loser.id}

        # drinks first: the loser drinks even if this duel kills them
        rule = c["rule"]
        lines = []
        if g.get("both_sips"):
            for p in (a, b):
                lines += self.drink(p, g["both_sips"], 0, self.t("reason_playing"))
        lines += self.drink(loser, rule["loser_sips"], rule["loser_shots"], self.t("reason_lost"))
        if rule["winner_sips"]:
            lines += self.drink(winner, rule["winner_sips"], 0, self.t("reason_won"))
        if rule["others_sips"]:
            others = [p for p in self.game.participants if p not in (a, b)]
            lines += self.drink_all(rule["others_sips"], self.t("reason_room", title=rule["title"]), others, who="others")
        give = None
        if rule["give_sips"]:
            give = self.t("give_sips", winner=winner.name, sips=i18n.plural(self.ctx.locale, rule["give_sips"], "sip"))
            self.ctx.log(give, "drink", winner)

        hp_before = loser.health
        if c["finale"]:
            damage = loser.health
            self.ctx.kill(loser, self.t("cause_finale", game=g["title"], winner=winner.name), winner)
        else:
            damage = c["damage"] + (10 if crit else 0)
            self.ctx.log(self.t("duel_damage", loser=loser.name, damage=damage), "hit", loser)
            self.ctx.damage(loser, damage, self.t("cause_duel", game=g["title"], winner=winner.name), winner)
        if not loser.alive:
            self.plan["fallen_today"] = [*self.plan.get("fallen_today", []), loser.id]

        choice.status = ChoiceStatus.RESOLVED
        choice.chosen_option = option
        choice.decided_by = "human"
        choice.outcome = text
        self.plan["since_duel"] = "result"
        self.game.stage = {"type": "result", "day": self.plan.get("day", 0), "choice_id": choice.id,
                           "a": a.id, "b": b.id, "winner": winner.id, "loser": loser.id, "game": g, "rule": rule,
                           "finale": c["finale"], "damage": damage, "hp_before": hp_before,
                           "died": not loser.alive, "crit": crit,
                           "rolls": rolls, "text": text, "drinks": lines, "give": give}

    def roll(self, a: Participant, b: Participant, g: dict) -> tuple[Participant, Participant, dict]:
        """Both roll d20 + stat + 3 per matching skill. Ties roll again."""
        def one(p: Participant) -> dict:
            die = self.rng.randint(1, 20)
            stat = self.ctx.stat(p, g["stat"])
            skill = 3 * sum(1 for s in g["skills"] if s in (p.tribute.skills or []))
            return {"die": die, "stat": stat, "skill": skill, "total": die + stat + skill}

        for _ in range(10):
            ra, rb = one(a), one(b)
            if ra["total"] != rb["total"]:
                break
        else:  # ten ties in a row: a coin decides
            ra["total"] += 1 if self.rng.random() < 0.5 else -1
        winner, loser = (a, b) if ra["total"] > rb["total"] else (b, a)
        return winner, loser, {str(a.id): ra, str(b.id): rb}

    # ---- arena events -----------------------------------------------------------
    def targets(self, e: ArenaEvent) -> list[Participant] | None:
        """Who the event hits. None = it can't happen right now. [] = it hits no one in particular."""
        alive = self.ctx.alive()
        everyone = self.game.participants
        fallen = [p for p in everyone if not p.alive]
        if e.needs_fallen and not fallen:
            return None
        if e.target == "none":
            return []
        if e.target == "all":
            return list(everyone)
        if e.target == "alive":
            return alive
        if e.target == "fallen":
            return fallen or None

        def extreme(key, highest: bool, pool=alive):
            pool = [p for p in pool if key(p) is not None]
            if not pool:
                return None
            best = (max if highest else min)(key(p) for p in pool)
            return [self.rng.choice([p for p in pool if key(p) == best])]

        tab = lambda p: p.sips + 3 * p.shots  # noqa: E731
        last = self.plan.get("last_duel") or {}
        match e.target:
            case "random":
                return [self.rng.choice(alive)] if alive else None
            case "lowest_hp":
                return extreme(lambda p: p.health, False)
            case "highest_hp":
                return extreme(lambda p: p.health, True)
            case "most_wins":
                return extreme(lambda p: self.record(p)["w"] or None, True)
            case "last_loser" | "last_winner":
                p = self.ctx.get(last.get("loser" if e.target == "last_loser" else "winner", -1))
                return [p] if p is not None and p.alive and self.plan.get("since_duel") == "result" else None
            case "drunkest":
                return extreme(lambda p: tab(p) or None, True)
            case "soberest":
                return extreme(tab, False, [p for p in alive if not p.sober])
            case "tallest" | "shortest":
                return extreme(lambda p: p.tribute.height_cm, e.target == "tallest")
            case "oldest" | "youngest":
                return extreme(lambda p: p.tribute.age, e.target == "oldest")
        return None

    def arena_event(self, phase: str) -> dict | None:
        day = self.plan.get("day", 1)
        recent = set(self.plan.get("recent_events", []))
        candidates = []
        for e in self.content.events:
            if e.phase not in (phase, "any") or e.min_day > day:
                continue
            who = self.targets(e)
            if who is not None:
                candidates.append((e, who))
        fresh = [c for c in candidates if c[0].key not in recent] or candidates
        if not fresh:
            return None
        e, who = self.rng.choices(fresh, weights=[max(1, c[0].weight) for c in fresh])[0]
        self.remember("recent_events", e.key, 12)
        single = who[0] if len(who) == 1 and e.target not in ("all", "alive", "fallen") else None
        text = i18n.fmt(e.text, name=single.name if single else "")
        self.ctx.log(f"{e.title}: {text}", "arena", *([single] if single else []))
        lines = []
        if e.sips or e.shots:
            if single:
                lines += self.drink(single, e.sips, e.shots, e.title)
            else:
                lines += self.drink_all(e.sips, e.title, who, shots=e.shots, who=e.target)
        if single and e.hp:
            single.health = max(1, min(100, single.health + e.hp))  # arena events never kill
        if single and e.others_sips:
            others = [p for p in self.ctx.alive() if p is not single]
            lines += self.drink_all(e.others_sips, e.title, others, who="others")
        return {"key": e.key, "title": e.title, "text": text, "target": single.id if single else None,
                "hp": e.hp if single else 0, "lines": lines}

    def hazard(self, key: str) -> dict:
        h = HAZARDS[key]
        announce, name = h.announce, key.replace("_", " ")
        if self.ctx.locale == "uk" and key in i18n.HAZARDS_UK:
            announce, name, _ = i18n.HAZARDS_UK[key]
        self.ctx.log(announce, "hazard")
        lines = []
        alive = self.ctx.alive()
        for p in self.rng.sample(alive, k=max(1, len(alive) // 3)):
            if self.ctx.check(p, h.stat, h.difficulty, h.skills):
                lines.append(self.ctx.log(self.t("hazard_escape", name=p.name, hazard=name), "hazard", p).text)
            else:
                hp = min(15, p.health - 1)  # hazards hurt, only duels kill
                if hp < 1:
                    lines.append(self.ctx.log(self.t("hazard_escape", name=p.name, hazard=name), "hazard", p).text)
                    continue
                p.health -= hp
                lines.append(self.ctx.log(self.t("hazard_hit", name=p.name, hp=hp), "hazard", p).text)
        return {"key": f"hazard:{key}", "title": name[:1].upper() + name[1:], "text": announce, "target": None,
                "hp": 0, "lines": lines}

    # ---- drinks -----------------------------------------------------------------
    def drink(self, p: Participant, sips: int, shots: int, reason: str, quiet: bool = False) -> list[str]:
        """Record a drink, enforcing the per-player limits: shots over max_shots become 2 sips each,
        and once max_sips is reached everything is water. Returns the feed line, if any."""
        if not sips and not shots:
            return []
        game = self.game
        notes = []
        allowed = max(0, game.max_shots - p.shots)
        if shots > allowed:
            sips += 2 * (shots - allowed)
            shots = allowed
            notes.append(self.t("note_shot_limit"))
        water = p.sober
        if not water and p.sips + sips > game.max_sips:
            water = True
            notes.append(self.t("note_sip_limit"))
        drink = Drink(game=game, participant=p, turn=game.turn, sips=sips, shots=shots, non_alcoholic=water,
                      reason=reason[:255])
        self.session.add(drink)  # p.drinks was loaded above, so the backref keeps p.sips current
        if quiet and not notes:
            return []
        extra = f" [{'; '.join(notes)}]" if notes else ""
        text = self.t("drinks", name=p.name, drink=i18n.amount(self.ctx.locale, sips, shots),
                      water=self.t("non_alcoholic") if water and not notes else "", reason=reason, notes=extra)
        return [self.ctx.log(text, "drink", p).text]

    def drink_all(self, sips: int, reason: str, people: list[Participant], shots: int = 0, who: str = "all") -> list[str]:
        """who: all | alive | fallen | others, for the feed line ("The fallen drink…")."""
        if not people or not (sips or shots):
            return []
        line = self.ctx.log(self.t(f"drinks_{who}", drink=i18n.amount(self.ctx.locale, sips, shots), reason=reason),
                            "drink").text
        lines = [line]
        for p in people:
            lines += self.drink(p, sips, shots, reason, quiet=True)
        return lines
