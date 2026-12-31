"""The built-in Gamemaker: party mode without an AI, driven by the event database.

plan_turn  picks one fitting event per living player (phase, arena, needs, items, other
           tributes, pacing), fills in names, and sometimes adds a toast for everyone.
resolve    rolls the dice for the chosen option and turns the template's outcome into the
           same Resolution an AI Gamemaker would return, so fates, escapes and drinks work
           exactly the same way.
"""

import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import i18n
from app.director.claude import DirectorError
from app.director.schemas import (
    ChallengeOut, DrinkAmount, DrinkOut, EffectOut, EscapeOut, EventOut, FateOut, OptionOut, Resolution, TurnPlan,
)
from app.engine.items import SUPPLIES, WEAPONS, weapon_bonus
from app.models import EventTemplate, PartyTask
from app.schemas.content import Check, Outcome, OptionSpec

TOAST_CHANCE = 0.3
ESCAPES = ["escape_1", "escape_2", "escape_3", "escape_4"]


def _fmt(text: str, names: dict) -> str:
    return i18n.fmt(text, **names)  # unknown placeholders stay visible instead of crashing


def _content_lang(session: Session, model, locale: str) -> str:
    """Use the game's language if there's enabled content in it, else English."""
    has = session.scalar(select(model.id).where(model.enabled, model.lang == locale).limit(1))
    return locale if has else "en"


class BuiltinDirector:
    def __init__(self, session: Session, rng: random.Random | None = None):
        self.session = session
        self.rng = rng or random.Random()

    # ---- planning ------------------------------------------------------------------
    def plan_turn(self, state: dict, *, language: str, pacing: str) -> TurnPlan:
        locale = state.get("locale", "en")
        lang = _content_lang(self.session, EventTemplate, locale)
        templates = self.session.scalars(
            select(EventTemplate).where(EventTemplate.enabled, EventTemplate.lang == lang)).all()
        if not templates:
            raise DirectorError(i18n.t(locale, "no_events"))
        alive = [t for t in state["tributes"] if t["alive"]]
        order = alive[:]
        self.rng.shuffle(order)

        events = []
        for me in order:
            candidates = []
            for tpl in templates:
                w = self._weight(tpl, me, alive, state)
                if w > 0:
                    candidates.append((tpl, w))
            if not candidates:
                continue  # the engine logs "lies low"
            opening = [c for c in candidates if "max_turn" in (c[0].requires or {})]
            if opening:  # opening events (the Cornucopia) always come first when they fit
                candidates = opening
            tpl = self.rng.choices([c[0] for c in candidates], weights=[c[1] for c in candidates])[0]
            other = self._pick_other(tpl.other, me, alive)
            item = next((i for i in me["inventory"] if i in tpl.requires.get("has_item", [])), None)
            names = self._names(me, other, item, state)
            events.append(EventOut(
                participant_id=me["participant_id"],
                involves=[other["participant_id"]] if other else [],
                prompt=_fmt(tpl.prompt, names),
                options=[OptionOut(key=o["key"], label=_fmt(o["label"], names)) for o in tpl.options],
                meta={"template": tpl.key, "lang": tpl.lang,
                      "other_id": other["participant_id"] if other else None, "item": item},
            ))

        drinks = []
        if state["turn"] > 1 and self.rng.random() < TOAST_CHANCE:
            task_lang = _content_lang(self.session, PartyTask, locale)
            toasts = self.session.scalars(select(PartyTask).where(
                PartyTask.enabled, PartyTask.kind == "toast", PartyTask.lang == task_lang)).all()
            if toasts:
                toast = self.rng.choice(toasts)
                drinks.append(DrinkOut(participant_id=None, sips=toast.sips, reason=toast.text.rstrip(".")))
        arena = state["arena"]
        narration = i18n.arena_description(locale, arena["name"], arena.get("description")) if state["turn"] == 1 else None
        return TurnPlan(narration=narration, events=events, drinks=drinks)

    def _weight(self, tpl: EventTemplate, me: dict, alive: list[dict], state: dict) -> float:
        req, day, target = tpl.requires or {}, state["day"], state.get("target_days", 5)
        arena = state["arena"]
        if tpl.phase != "any" and tpl.phase != state["phase"]:
            return 0
        if tpl.terrains and arena["terrain"] not in tpl.terrains:
            return 0
        checks = [
            ("has_item", lambda v: any(i in me["inventory"] for i in v)),
            ("feature", lambda v: any(f in arena["features"] for f in v)),
            ("thirst_min", lambda v: me["thirst"] >= v),
            ("hunger_min", lambda v: me["hunger"] >= v),
            ("health_max", lambda v: me["health"] <= v),
            ("min_day", lambda v: day >= v),
            ("max_day", lambda v: day <= v),
            ("max_turn", lambda v: state["turn"] <= v),
            ("min_alive", lambda v: len(alive) >= v),
            ("max_alive", lambda v: len(alive) <= v),
            ("finale", lambda v: not v or day >= target),
        ]
        if any(k in req and not ok(req[k]) for k, ok in checks):
            return 0
        if tpl.other != "none" and not self._others(tpl.other, me, alive):
            return 0
        # Pacing: deadly events grow likelier as the planned end nears, and from the planned
        # last day on the arena is mostly deadly events (aim: finish around target_days).
        pressure = min(3.0, day / max(1, target))
        weight = tpl.weight * (1 + tpl.deadliness * pressure * 1.5)
        if day >= target and tpl.deadliness < 2 and tpl.weight < 1000:
            weight *= 0.15
        return weight

    @staticmethod
    def _others(kind: str, me: dict, alive: list[dict]) -> list[dict]:
        others = [t for t in alive if t["participant_id"] != me["participant_id"]]
        allied = lambda t: me["alliance_id"] is not None and t["alliance_id"] == me["alliance_id"]
        if kind == "rival":
            return [t for t in others if not allied(t)]
        if kind == "ally":
            return [t for t in others if allied(t)]
        return others

    def _pick_other(self, kind: str, me: dict, alive: list[dict]) -> dict | None:
        if kind == "none":
            return None
        return self.rng.choice(self._others(kind, me, alive))

    @staticmethod
    def _names(me: dict, other: dict | None, item: str | None, state: dict) -> dict:
        loc = state.get("locale", "en")
        return {"name": me["name"], "other": other["name"] if other else i18n.t(loc, "someone"),
                "item": i18n.item_name(loc, item or "knife"), "arena": i18n.arena_name(loc, state["arena"]["name"])}

    # ---- resolving -----------------------------------------------------------------
    def resolve(self, state: dict, event: dict, option: dict, *, language: str, pacing: str) -> Resolution:
        meta = event.get("meta") or {}
        locale = state.get("locale", "en")
        tpl = self.session.scalar(select(EventTemplate).where(
            EventTemplate.key == meta.get("template"), EventTemplate.lang == meta.get("lang", "en")))
        raw = next((o for o in (tpl.options if tpl else []) if o["key"] == option["key"]), None)
        if raw is None:
            raise DirectorError(i18n.t(locale, "template_gone"))
        spec = OptionSpec.model_validate(raw)
        by_id = {t["participant_id"]: t for t in state["tributes"]}
        me = by_id[event["decider_id"]]
        other = by_id.get(meta.get("other_id")) if meta.get("other_id") else None
        names = self._names(me, other, meta.get("item"), state)
        if other is not None and not other["alive"]:
            return Resolution(outcome=i18n.t(locale, "other_gone", name=me["name"], other=other["name"]))

        roll_text = ""
        if spec.check:
            success, roll_text = self._roll(spec.check, me, other, locale)
            outcome = spec.success if success else spec.failure
        else:
            outcome = spec.outcome
        assert outcome is not None
        return self._to_resolution(outcome, me, other, names, roll_text, state)

    def _stat(self, t: dict, stat: str, skills: list[str]) -> int:
        value = t["stats"][stat]
        h = t.get("height_cm")
        if h:
            if stat == "strength" and h >= 185:
                value += 1
            if stat == "stealth":
                value += 1 if h <= 160 else (-1 if h >= 190 else 0)
        if t["health"] < 40 and stat in ("strength", "agility"):
            value -= 2
        value += 3 * sum(1 for s in skills if s in (t.get("skills") or []))
        if stat == "strength":
            value += weapon_bonus(t["inventory"], t.get("skills") or [])
        return value

    def _roll(self, check: Check, me: dict, other: dict | None, locale: str = "en") -> tuple[bool, str]:
        mine = self.rng.randint(1, 20) + self._stat(me, check.stat, check.skills)
        label = i18n.stat_name(locale, check.stat)
        if check.vs:
            assert other is not None
            theirs = self.rng.randint(1, 20) + self._stat(other, check.stat, check.skills)
            return mine >= theirs, i18n.t(locale, "roll_vs", stat=label, name=me["name"], mine=mine,
                                          other=other["name"], theirs=theirs)
        return mine >= check.dc, i18n.t(locale, "roll_dc", stat=label, total=mine, dc=check.dc)

    def _items(self, items: list[str]) -> list[str]:
        pick = {"@weapon": lambda: self.rng.choice(list(WEAPONS)), "@supply": lambda: self.rng.choice(SUPPLIES)}
        return [pick[i]() if i in pick else i for i in items]

    def _to_resolution(self, oc: Outcome, me: dict, other: dict | None, names: dict, roll_text: str,
                       state: dict) -> Resolution:
        pid = {"me": me["participant_id"], "other": other["participant_id"] if other else None}
        effects = []
        for who, eff in (("me", oc.me), ("other", oc.other)):
            if eff and pid[who] is not None:
                effects.append(EffectOut(participant_id=pid[who], health_delta=eff.health, hunger_delta=eff.hunger,
                                         thirst_delta=eff.thirst, add_items=self._items(eff.add_items),
                                         remove_items=eff.remove_items))
        if oc.ally and other:
            effects.append(EffectOut(participant_id=pid["me"], ally_with=pid["other"]))
        if oc.break_alliance:
            effects.append(EffectOut(participant_id=pid["me"], leave_alliance=True))

        locale = state.get("locale", "en")
        drinks = [DrinkOut(participant_id=None if d.who == "all" else pid[d.who], sips=d.sips, shots=d.shots,
                           reason=_fmt(d.reason, names) or i18n.t(locale, "reason_gamemaker"))
                  for d in oc.drinks if d.who == "all" or pid[d.who] is not None]

        fates = []
        if oc.fate and pid[oc.fate.who] is not None:
            f = oc.fate
            if f.kind == "injury" and state["day"] >= state.get("target_days", 5):
                f = f.model_copy(update={"damage": min(95, f.damage + 25)})  # the finale hurts more
            doomed = me if f.who == "me" else other
            killer = (me if f.killer == "me" else other) if f.killer else None
            fates.append(FateOut(
                participant_id=doomed["participant_id"], kind=f.kind, damage=f.damage,
                cause=_fmt(f.cause, names), killer_id=killer["participant_id"] if killer else None,
                fate_text=_fmt(f.text, names), drink=DrinkAmount(sips=f.drink.sips, shots=f.drink.shots),
                escape=self._escape(doomed, killer, f, state),
            ))
        return Resolution(outcome=_fmt(oc.text, names) + roll_text, effects=effects, fates=fates, drinks=drinks)

    def _escape(self, doomed: dict, killer: dict | None, fate, state: dict) -> EscapeOut:
        pay = DrinkAmount(shots=min(2, fate.drink.shots + 1))  # always more than the base drink
        locale = state.get("locale", "en")
        lang = _content_lang(self.session, PartyTask, locale)
        tasks = self.session.scalars(select(PartyTask).where(PartyTask.enabled, PartyTask.lang == lang)).all()
        alive_others = [t for t in state["tributes"] if t["alive"] and t["participant_id"] != doomed["participant_id"]]

        challenge = None
        challenges = [t for t in tasks if t.kind == "challenge" and (alive_others or not t.needs_opponent)]
        if challenges:
            task = self.rng.choice(challenges)
            opponent = None
            if task.needs_opponent:
                opponent = killer if killer and killer["alive"] and killer is not doomed else self.rng.choice(alive_others)
            challenge = ChallengeOut(text=task.text, opponent_id=opponent["participant_id"] if opponent else None)
        dares = [t for t in tasks if t.kind == "dare"]
        dare = self.rng.choice(dares).text if dares else None
        escaped = fate.escaped_text or i18n.t(locale, self.rng.choice(ESCAPES))
        return EscapeOut(pay=pay, challenge=challenge, dare=dare, escaped_text=_fmt(escaped, {"name": doomed["name"]}))
