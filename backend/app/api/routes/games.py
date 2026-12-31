from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.engine import GameError, advance, create_game, resolve_choice
from app.engine.duel import advance_duel, resolve_duel
from app.models import Arena, Game, GameEvent, GameMode, Tribute
from app.schemas.game import ChoiceAnswer, ChoiceRead, DrinkRead, EventRead, GameCreate, GameDetail, GameSummary

router = APIRouter(prefix="/games", tags=["games"])


def _get_or_404(session: Session, game_id: int) -> Game:
    # Lock the row so two concurrent "advance" calls can't run the same step twice.
    game = session.scalar(select(Game).where(Game.id == game_id).with_for_update())
    if game is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Game not found")
    return game


@router.get("", response_model=list[GameSummary])
def list_games(session: Session = Depends(get_session)):
    return session.scalars(select(Game).order_by(Game.id.desc())).all()


@router.delete("", status_code=status.HTTP_200_OK)
def delete_all_games(session: Session = Depends(get_session)):
    """Delete every game with its feed, choices and drinks. Tributes and content stay."""
    games = session.scalars(select(Game)).all()
    for g in games:
        session.delete(g)
    session.commit()
    return {"games": len(games)}


@router.post("", response_model=GameDetail, status_code=status.HTTP_201_CREATED)
def new_game(data: GameCreate, session: Session = Depends(get_session)):
    settings: dict = {"locale": data.locale}
    if data.mode == GameMode.PARTY:
        if not data.players_are_adults:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                "Party mode is a drinking game: confirm all players are of legal drinking age")
        settings |= data.model_dump(include={"max_shots", "max_sips"})
        settings["plan"] = {"pace": data.pace, "day": 0, "phase": "night"}
    arena = session.get(Arena, data.arena_id)
    if arena is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arena not found")
    ids = [e.tribute_id for e in data.tributes]
    if len(set(ids)) != len(ids):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A tribute can only enter once")
    tributes = {t.id: t for t in session.scalars(select(Tribute).where(Tribute.id.in_(ids)))}
    missing = set(ids) - set(tributes)
    if missing:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Tributes not found: {sorted(missing)}")
    try:
        game = create_game(session, name=data.name, arena=arena, seed=data.seed, mode=data.mode,
                           settings=settings, sober_tribute_ids={e.tribute_id for e in data.tributes if e.sober},
                           entries=[(tributes[e.tribute_id], e.controller) for e in data.tributes])
    except GameError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))
    session.commit()
    return game


@router.get("/{game_id}", response_model=GameDetail)
def get_game(game_id: int, session: Session = Depends(get_session)):
    return _get_or_404(session, game_id)


@router.delete("/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_game(game_id: int, session: Session = Depends(get_session)):
    session.delete(_get_or_404(session, game_id))
    session.commit()


@router.get("/{game_id}/events", response_model=list[EventRead])
def get_events(game_id: int, after_id: int = 0, session: Session = Depends(get_session)):
    """Use after_id to poll only new log lines."""
    _get_or_404(session, game_id)
    return session.scalars(
        select(GameEvent).where(GameEvent.game_id == game_id, GameEvent.id > after_id).order_by(GameEvent.id)
    ).all()


@router.get("/{game_id}/choices", response_model=list[ChoiceRead])
def get_choices(game_id: int, session: Session = Depends(get_session)):
    """Full decision history (useful for replays and as ML training data)."""
    return _get_or_404(session, game_id).choices


@router.get("/{game_id}/drinks", response_model=list[DrinkRead])
def get_drinks(game_id: int, session: Session = Depends(get_session)):
    """The drinking tab (party mode)."""
    return _get_or_404(session, game_id).drinks


@router.post("/{game_id}/advance", response_model=GameDetail)
def advance_game(game_id: int, session: Session = Depends(get_session)):
    """Classic: the next day or night. Party: the next step (a duel, its result, an arena event…)."""
    game = _get_or_404(session, game_id)
    try:
        if game.mode == GameMode.PARTY:
            advance_duel(session, game)
        else:
            advance(session, game)
    except GameError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    session.commit()
    return game


@router.post("/{game_id}/choices/{choice_id}", response_model=GameDetail)
def answer_choice(game_id: int, choice_id: int, answer: ChoiceAnswer, session: Session = Depends(get_session)):
    """Classic: a tribute's decision. Party: the duel's winner ("a" / "b"), "roll" for dice, or "swap"."""
    game = _get_or_404(session, game_id)
    try:
        if game.mode == GameMode.PARTY:
            resolve_duel(session, game, choice_id, answer.option)
        else:
            resolve_choice(session, game, choice_id, answer.option)
    except GameError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    session.commit()
    return game
