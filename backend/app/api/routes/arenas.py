from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.engine.hazards import HAZARDS
from app.models import Arena
from app.schemas.arena import ArenaCreate, ArenaRead

router = APIRouter(prefix="/arenas", tags=["arenas"])


@router.get("", response_model=list[ArenaRead])
def list_arenas(session: Session = Depends(get_session)):
    return session.scalars(select(Arena).order_by(Arena.name)).all()


@router.get("/hazards", response_model=list[str])
def list_hazards():
    return sorted(HAZARDS)


@router.get("/{arena_id}", response_model=ArenaRead)
def get_arena(arena_id: int, session: Session = Depends(get_session)):
    arena = session.get(Arena, arena_id)
    if arena is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arena not found")
    return arena


@router.post("", response_model=ArenaRead, status_code=status.HTTP_201_CREATED)
def create_arena(data: ArenaCreate, session: Session = Depends(get_session)):
    arena = Arena(**data.model_dump())
    session.add(arena)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Arena name already exists")
    session.refresh(arena)
    return arena
