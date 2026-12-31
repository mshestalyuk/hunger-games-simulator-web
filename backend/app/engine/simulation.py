"""Game loop.

advance()        -> runs one turn (day or night). Bot choices resolve instantly;
                    human choices are left pending and the game waits.
resolve_choice() -> a human answers a pending choice. When none are left the game
                    can advance again.

Every turn uses its own RNG seeded from (game.seed, turn), so games are replayable.
"""

import random
from dataclasses import asdict

from sqlalchemy.orm import Session

from app import i18n
from app.engine.context import TurnContext
from app.engine.events import CHOICE_EVENTS, EVENTS, AutoEvent, ChoiceEvent
from app.engine.hazards import HAZARDS
from app.engine.policies import DecisionPolicy, get_policy
from app.models import Arena, Choice, ChoiceStatus, Game, GameEvent, GameMode, GameStatus, Participant, Tribute

MAX_TURNS = 60  # safety net: the Gamemakers force an ending
MAX_TRIBUTES = 12


class GameError(Exception):
    pass


def create_game(session: Session, *, name: str, arena: Arena, entries: list[tuple[Tribute, str]],
                seed: int | None = None, mode: str = GameMode.CLASSIC, settings: dict | None = None,
                sober_tribute_ids: set[int] = frozenset()) -> Game:
    """settings: game options (locale, and for party mode: max_shots, max_sips, plan)."""
    if not 2 <= len(entries) <= MAX_TRIBUTES:
        raise GameError(f"A game needs 2 to {MAX_TRIBUTES} tributes.")
    game = Game(name=name, arena=arena, turn=0, status=GameStatus.IN_PROGRESS, mode=mode,
                seed=seed if seed is not None else random.randrange(2**31), **(settings or {}))
    for tribute, controller in entries:
        if mode == GameMode.PARTY:
            controller = "human"  # every tribute is a real player
        game.participants.append(Participant(tribute=tribute, controller=controller, inventory=[],
                                             alive=True, health=100, hunger=0, thirst=0, kills=0,
                                             sober=tribute.id in sober_tribute_ids))
    session.add(game)
    loc = game.locale or "en"
    session.add(GameEvent(game=game, turn=0, kind="system", participant_ids=[],
                          text=i18n.t(loc, "games_begin", arena=i18n.arena_name(loc, arena.name),
                                      count=i18n.plural(loc, len(entries), "tribute"))))
    session.flush()
    return game


def advance(session: Session, game: Game, policy: DecisionPolicy | None = None) -> list[GameEvent]:
    if game.status == GameStatus.FINISHED:
        raise GameError("The game is over.")
    if game.status == GameStatus.AWAITING_CHOICES:
        raise GameError("Some tributes still have to decide.")
    policy = policy or get_policy()

    game.turn += 1
    ctx = TurnContext(session, game, random.Random(f"{game.seed}:{game.turn}"))
    ctx.log(phase_header(ctx), "system")

    if game.turn > 1:
        _apply_needs(ctx)
        _maybe_hazard(ctx)
    if game.turn >= MAX_TURNS:
        _force_finale(ctx)

    order = ctx.alive()
    ctx.rng.shuffle(order)
    for p in order:
        if p.alive and p.id not in ctx.busy:
            _run_event_for(ctx, p, policy)

    _update_status(ctx)
    session.flush()
    return [e for e in game.events if e.turn == game.turn]


def phase_header(ctx: TurnContext) -> str:
    return ctx.t("phase_header", phase=ctx.t(f"phase.{ctx.game.phase}"), day=ctx.game.day)


def resolve_choice(session: Session, game: Game, choice_id: int, option: str) -> Choice:
    choice = next((c for c in game.choices if c.id == choice_id), None)
    if choice is None:
        raise GameError("Choice not found.")
    if choice.status != ChoiceStatus.PENDING:
        raise GameError(f"Choice is already {choice.status}.")
    ctx = TurnContext(session, game, random.Random(f"{game.seed}:{game.turn}:choice:{choice.id}"))
    _apply_choice(ctx, choice, option, decided_by="human")
    _update_status(ctx)
    session.flush()
    return choice


# ---------------------------------------------------------------------------

def _run_event_for(ctx: TurnContext, p: Participant, policy: DecisionPolicy) -> None:
    ctx.busy.add(p.id)
    candidates = [(e, e.weight(ctx, p)) for e in EVENTS if ctx.game.phase in e.phases]
    candidates = [(e, w) for e, w in candidates if w > 0]
    while candidates:
        event = ctx.rng.choices([e for e, _ in candidates], weights=[w for _, w in candidates])[0]
        if isinstance(event, AutoEvent):
            event.run(ctx, p)
            return
        assert isinstance(event, ChoiceEvent)
        spec = event.build(ctx, p)
        if spec is None:  # not possible right now, try something else
            candidates = [(e, w) for e, w in candidates if e is not event]
            continue
        ctx.busy.update(q.id for q in spec.involved)
        choice = Choice(game=ctx.game, participant=p, turn=ctx.game.turn, event_key=event.key,
                        prompt=spec.prompt, options=[asdict(o) for o in spec.options],
                        context=spec.context, status=ChoiceStatus.PENDING)
        ctx.session.add(choice)
        if p.controller == "bot":
            _apply_choice(ctx, choice, policy.choose(ctx, p, choice), decided_by="bot")
        return


def _apply_choice(ctx: TurnContext, choice: Choice, option: str, decided_by: str) -> None:
    if option not in {o["key"] for o in choice.options}:
        raise GameError(f"Invalid option '{option}'.")
    p = choice.participant
    others = [q for q in [ctx.get(choice.context.get("other_id", -1))] if q is not None]
    log_line = ctx.log("", choice.event_key, p, *others)  # placeholder keeps log order: outcome before deaths
    outcome = CHOICE_EVENTS[choice.event_key].resolve(ctx, p, option, choice.context)
    log_line.text = outcome
    choice.status = ChoiceStatus.RESOLVED
    choice.chosen_option = option
    choice.decided_by = decided_by
    choice.outcome = outcome


def _apply_needs(ctx: TurnContext) -> None:
    a = ctx.arena
    thirst_rate = 8 + max(0, 5 - a.water_availability) * 2 + (5 if a.climate == "hot" else 0)
    hunger_rate = 6 + max(0, 5 - a.food_availability)
    for p in ctx.alive():
        p.thirst = min(100, p.thirst + thirst_rate)
        p.hunger = min(100, p.hunger + hunger_rate)
        if p.thirst >= 100:
            ctx.damage(p, 20, ctx.t("cause_dehydration"))
        if p.alive and p.hunger >= 100:
            ctx.damage(p, 15, ctx.t("cause_starved"))


def _maybe_hazard(ctx: TurnContext) -> None:
    a = ctx.arena
    if not a.hazards or ctx.rng.random() >= a.hazard_frequency / 20:
        return
    key = ctx.rng.choice(a.hazards)
    hazard = HAZARDS.get(key)
    alive = ctx.alive()
    if hazard is None or not alive:
        return
    announce, name, cause = hazard.announce, key.replace("_", " "), hazard.death_cause
    if ctx.locale == "uk" and key in i18n.HAZARDS_UK:
        announce, name, cause = i18n.HAZARDS_UK[key]
    ctx.log(announce, "hazard")
    for p in ctx.rng.sample(alive, k=max(1, len(alive) // 3)):
        if ctx.check(p, hazard.stat, hazard.difficulty, hazard.skills):
            ctx.log(ctx.t("hazard_escape", name=ctx.n(p), hazard=name), "hazard", p)
        elif not ctx.damage(p, ctx.rng.randint(*hazard.damage), cause):
            ctx.log(ctx.t("hazard_hurt", name=ctx.n(p), hazard=name), "hazard", p)


def _force_finale(ctx: TurnContext) -> None:
    alive = sorted(ctx.alive(), key=lambda p: p.health, reverse=True)
    if len(alive) <= 1:
        return
    ctx.log(ctx.t("finale"), "hazard")
    for p in alive[1:]:
        ctx.kill(p, ctx.t("finale_cause"))


def _update_status(ctx: TurnContext) -> None:
    game = ctx.game
    if any(c.status == ChoiceStatus.PENDING for c in game.choices):
        game.status = GameStatus.AWAITING_CHOICES
        return
    alive = ctx.alive()
    if len(alive) > 1:
        game.status = GameStatus.IN_PROGRESS
        return
    game.status = GameStatus.FINISHED
    if alive:
        alive[0].placement = 1
        ctx.log(ctx.t("victory", name=ctx.n(alive[0])), "victory", alive[0])
    else:
        ctx.log(ctx.t("no_victor"), "victory")
