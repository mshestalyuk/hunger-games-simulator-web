"""Party mode: Claude is the Gamemaker, every tribute is a real player, and it's a drinking game.

Flow per phase:
  advance()  -> Gamemaker plans one event per living player  -> Choice(kind="event")
  player answers an event -> Gamemaker decides the outcome:
      effects (small, applied now) + drinks (applied now) + fates (death/injury, NOT applied yet)
  each fate -> Choice(kind="escape") for the doomed player:
      accept    -> fate happens, drink the base drink
      pay       -> drink more, fate cancelled
      challenge -> Choice(kind="judge"): the group rules pass/fail
      dare      -> Choice(kind="judge"): did they do it?
  judge pass -> fate cancelled; fail -> fate happens + base drink + FAIL_EXTRA_SIPS

The Gamemaker never touches the database directly: everything it returns is parsed,
clamped and checked against the real game state first (app.director.schemas).
"""

import random
import re

from sqlalchemy.orm import Session

from app import i18n
from app.director import Director
from app.director.schemas import DrinkAmount, FateOut, Resolution
from app.director.state import build_state, pacing_hint
from app.engine.context import TurnContext
from app.engine.simulation import GameError, _force_finale, _update_status, phase_header
from app.models import Choice, ChoiceStatus, Drink, Game, GameStatus, Participant

FAIL_EXTRA_SIPS = 2


# ---- public API -------------------------------------------------------------

def advance_party(session: Session, game: Game, director: Director) -> None:
    if game.status == GameStatus.FINISHED:
        raise GameError("The game is over.")
    if game.status == GameStatus.AWAITING_CHOICES:
        raise GameError("Some players still have to decide.")

    game.turn += 1
    ctx = TurnContext(session, game, random.Random())
    ctx.log(phase_header(ctx), "system")

    if game.day > game.target_days * 2:  # safety net if the AI never wraps up
        _force_finale(ctx)
        _update_status(ctx)
        session.flush()
        return

    # The AI call happens before anything else is written, so a failure leaves no half-turn behind
    # (the route rolls back the turn counter and header).
    plan = director.plan_turn(build_state(game), language=game.language, pacing=pacing_hint(game))

    _rising_needs(ctx)
    if plan.narration:
        ctx.log(plan.narration, "narration")
    for d in plan.drinks:
        _drink_targets(ctx, d.participant_id, d, d.reason or ctx.t("reason_gamemaker"))

    alive = {p.id: p for p in ctx.alive()}
    planned: set[int] = set()
    for ev in plan.events:
        p = alive.get(ev.participant_id)
        options = _clean_options(ev.options)
        if p is None or p.id in planned or len(options) < 2:
            continue
        planned.add(p.id)
        involves = [i for i in ev.involves if i in alive and i != p.id]
        session.add(Choice(game=game, participant=p, turn=game.turn, kind="event", event_key="ai",
                           prompt=ev.prompt, options=options, context={"involves": involves, "meta": ev.meta},
                           status=ChoiceStatus.PENDING))
    for p in alive.values():
        if p.id not in planned:  # the AI forgot someone
            ctx.log(ctx.t("lies_low", name=p.name, phase=ctx.t(f"phase.{game.phase}").lower()), "wander", p)

    _update_status(ctx)
    session.flush()


def resolve_party_choice(session: Session, game: Game, choice_id: int, option: str, director: Director) -> Choice:
    choice = next((c for c in game.choices if c.id == choice_id), None)
    if choice is None:
        raise GameError("Choice not found.")
    if choice.status != ChoiceStatus.PENDING:
        raise GameError(f"Choice is already {choice.status}.")
    chosen = next((o for o in choice.options if o["key"] == option), None)
    if chosen is None:
        raise GameError(f"Invalid option '{option}'.")

    ctx = TurnContext(session, game, random.Random())
    if choice.kind == "event":
        outcome = _resolve_event(ctx, choice, chosen, director)
    elif choice.kind == "escape":
        outcome = _resolve_escape(ctx, choice, option)
    elif choice.kind == "judge":
        outcome = _resolve_judge(ctx, choice, option)
    else:
        raise GameError(f"Unknown choice kind '{choice.kind}'.")

    choice.status = ChoiceStatus.RESOLVED
    choice.chosen_option = option
    choice.decided_by = "human"
    choice.outcome = outcome
    _update_status(ctx)
    session.flush()
    return choice


def _rising_needs(ctx: TurnContext) -> None:
    """Hunger and thirst creep up each phase so food and water events come into play.
    Never lethal on its own: deaths in party mode always come as escapable fates."""
    if ctx.game.turn <= 1:
        return
    for p in ctx.alive():
        p.hunger = min(100, p.hunger + 6)
        p.thirst = min(100, p.thirst + 8)
        if p.thirst >= 100 or p.hunger >= 100:
            p.health = max(1, p.health - 10)


# ---- event -> outcome -------------------------------------------------------

def _resolve_event(ctx: TurnContext, choice: Choice, chosen: dict, director: Director) -> str:
    game, p = ctx.game, choice.participant
    event = {"decider_id": p.id, "decider": p.name, "prompt": choice.prompt,
             "options": choice.options, "involves": choice.context.get("involves", []),
             "meta": choice.context.get("meta") or {}}
    res: Resolution = director.resolve(build_state(game), event, chosen,
                                       language=game.language, pacing=pacing_hint(game))

    involved = [q for q in (ctx.get(i) for i in event["involves"]) if q]
    ctx.log(res.outcome, "ai_event", p, *involved)

    for e in res.effects:
        q = _living(ctx, e.participant_id)
        if q is None:
            continue
        q.health = max(1, min(100, q.health + e.health_delta))  # effects never kill; fates do
        q.hunger = max(0, min(100, q.hunger + e.hunger_delta))
        q.thirst = max(0, min(100, q.thirst + e.thirst_delta))
        for item in e.remove_items:
            ctx.take(q, item)
        for item in e.add_items[:3]:
            ctx.give(q, item.strip()[:40])
        if e.leave_alliance:
            q.alliance_id = None
        ally = _living(ctx, e.ally_with) if e.ally_with else None
        if ally is not None and ally is not q:
            q.alliance_id = ally.alliance_id = ally.alliance_id or q.alliance_id or ctx.next_alliance_id()

    for d in res.drinks:
        _drink_targets(ctx, d.participant_id, d, d.reason or ctx.t("reason_gamemaker"))

    seen: set[int] = set()
    for fate in res.fates:
        target = _living(ctx, fate.participant_id)
        if target is None or target.id in seen:
            continue
        seen.add(target.id)
        _offer_escape(ctx, target, fate, source_choice=choice)
    return res.outcome


def _offer_escape(ctx: TurnContext, p: Participant, fate: FateOut, source_choice: Choice) -> None:
    esc = fate.escape
    drink = fmt(ctx, fate.drink)
    options = [{"key": "accept", "label": ctx.t("esc_accept", drink=drink) if drink else ctx.t("esc_accept_free")}]
    if esc.pay and (esc.pay.sips or esc.pay.shots):
        options.append({"key": "pay", "label": ctx.t("esc_pay", drink=fmt(ctx, esc.pay))})
    if esc.challenge and esc.challenge.text:
        opponent = _living(ctx, esc.challenge.opponent_id) if esc.challenge.opponent_id else None
        if opponent and opponent is not p:
            label = ctx.t("esc_challenge_vs", opponent=opponent.name, text=esc.challenge.text)
        else:
            label = ctx.t("esc_challenge", text=esc.challenge.text)
        options.append({"key": "challenge", "label": label})
    if esc.dare:
        options.append({"key": "dare", "label": ctx.t("esc_dare", text=esc.dare)})
    ctx.session.add(Choice(
        game=ctx.game, participant=p, turn=ctx.game.turn, kind="escape", event_key="fate",
        prompt=ctx.t("esc_prompt", fate=fate.fate_text, name=p.name), options=options,
        context={"fate": fate.model_dump(), "source_choice_id": source_choice.id},
        status=ChoiceStatus.PENDING,
    ))
    ctx.log(ctx.t("danger_death" if fate.kind == "death" else "danger_injury", name=p.name), "fate", p)


# ---- escapes ----------------------------------------------------------------

def _resolve_escape(ctx: TurnContext, choice: Choice, option: str) -> str:
    p = choice.participant
    fate = FateOut.model_validate(choice.context["fate"])
    if option == "accept":
        _drink(ctx, p, fate.drink, ctx.t("reason_accepted", cause=fate.cause))
        return _apply_fate(ctx, p, fate)
    if option == "pay":
        assert fate.escape.pay is not None
        _drink(ctx, p, fate.escape.pay, ctx.t("reason_paid"))
        ctx.log(fate.escape.escaped_text, "escape", p)
        return fate.escape.escaped_text

    # challenge / dare -> the group judges
    if option == "challenge":
        assert fate.escape.challenge is not None
        opponent = _living(ctx, fate.escape.challenge.opponent_id) if fate.escape.challenge.opponent_id else None
        text = fate.escape.challenge.text
        if opponent and opponent is not p:
            prompt = ctx.t("judge_challenge_vs", name=p.name, opponent=opponent.name, text=text)
        else:
            prompt = ctx.t("judge_challenge", name=p.name, text=text)
        options = [{"key": "pass", "label": ctx.t("judge_won", name=p.name)},
                   {"key": "fail", "label": ctx.t("judge_lost", name=p.name)}]
    else:
        prompt = ctx.t("judge_dare", name=p.name, text=fate.escape.dare)
        options = [{"key": "pass", "label": ctx.t("judge_did")}, {"key": "fail", "label": ctx.t("judge_refused")}]
    ctx.session.add(Choice(game=ctx.game, participant=p, turn=ctx.game.turn, kind="judge", event_key=option,
                           prompt=prompt, options=options, context={"fate": choice.context["fate"]},
                           status=ChoiceStatus.PENDING))
    ctx.log(ctx.t(f"tries_{option}", name=p.name), "escape", p)
    return ctx.t(f"chose_{option}", name=p.name)


def _resolve_judge(ctx: TurnContext, choice: Choice, option: str) -> str:
    p = choice.participant
    fate = FateOut.model_validate(choice.context["fate"])
    if option == "pass":
        ctx.log(fate.escape.escaped_text, "escape", p)
        return fate.escape.escaped_text
    penalty = DrinkAmount.model_construct(sips=fate.drink.sips + FAIL_EXTRA_SIPS, shots=fate.drink.shots)
    _drink(ctx, p, penalty, ctx.t(f"reason_failed_{choice.event_key}"))
    return _apply_fate(ctx, p, fate)


def _apply_fate(ctx: TurnContext, p: Participant, fate: FateOut) -> str:
    killer = _living(ctx, fate.killer_id) if fate.killer_id else None
    killer = killer if killer is not p else None
    if [q.id for q in ctx.alive()] == [p.id]:
        # e.g. the last two doomed each other in the same phase: there must be a victor
        text = ctx.t("last_standing", name=p.name)
        ctx.log(text, "escape", p)
        return text
    ctx.log(fate.fate_text, "fate", p)
    if fate.kind == "death":
        ctx.kill(p, fate.cause, killer)
    else:
        ctx.damage(p, fate.damage, ctx.t("cause_wounds", cause=fate.cause), killer)
    return fate.fate_text


# ---- drinks -----------------------------------------------------------------

def fmt(ctx: TurnContext, d: DrinkAmount) -> str:
    return i18n.amount(ctx.locale, d.sips, d.shots)


def _drink_targets(ctx: TurnContext, participant_id: int | None, amount: DrinkAmount, reason: str) -> None:
    if participant_id is None:  # everyone, the fallen keep drinking as ghosts
        if amount.sips or amount.shots:
            ctx.log(ctx.t("everyone_drinks", drink=fmt(ctx, amount), reason=reason), "drink")
        for q in ctx.game.participants:
            _drink(ctx, q, amount, reason, quiet=True)
        return
    q = ctx.get(participant_id)
    if q is not None:
        _drink(ctx, q, amount, reason)


def _drink(ctx: TurnContext, p: Participant, amount: DrinkAmount, reason: str, quiet: bool = False) -> None:
    """Record a drink, enforcing the per-player limits: shots over max_shots become 2 sips
    each, and once max_sips is reached everything is water."""
    sips, shots = amount.sips, amount.shots
    if not sips and not shots:
        return
    game = ctx.game
    notes = []
    allowed_shots = max(0, game.max_shots - p.shots)
    if shots > allowed_shots:
        sips += 2 * (shots - allowed_shots)
        shots = allowed_shots
        notes.append(ctx.t("note_shot_limit"))
    non_alcoholic = p.sober
    if not non_alcoholic and p.sips + sips > game.max_sips:
        non_alcoholic = True
        notes.append(ctx.t("note_sip_limit"))

    drink = Drink(game=game, participant=p, turn=game.turn, sips=sips, shots=shots,
                  non_alcoholic=non_alcoholic, reason=reason[:255])
    ctx.session.add(drink)
    if quiet and not notes:  # already announced as "Everyone drinks…"
        return
    water = ctx.t("non_alcoholic") if non_alcoholic and not notes else ""
    extra = f" [{'; '.join(notes)}]" if notes else ""
    ctx.log(ctx.t("drinks", name=p.name, drink=i18n.amount(ctx.locale, sips, shots), water=water, reason=reason,
                  notes=extra), "drink", p)


# ---- helpers ----------------------------------------------------------------

def _living(ctx: TurnContext, participant_id: int | None) -> Participant | None:
    p = ctx.get(participant_id) if participant_id is not None else None
    return p if p is not None and p.alive else None


def _clean_options(options) -> list[dict]:
    cleaned, keys = [], set()
    for i, o in enumerate(options[:4]):
        key = re.sub(r"[^a-z0-9_]+", "_", o.key.lower()).strip("_")[:40] or f"option_{i + 1}"
        if key in keys:
            key = f"{key}_{i + 1}"
        keys.add(key)
        if o.label.strip():
            cleaned.append({"key": key, "label": o.label.strip()})
    return cleaned
