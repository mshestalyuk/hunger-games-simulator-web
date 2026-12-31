"""Party content: duel games, drink rules, arena events. List (by language), add your own,
switch any on/off, delete your own. Built-in rows can only be switched off: the seed would
bring them back on the next restart."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Base, get_session
from app.models import ArenaEvent, DrinkRule, DuelGame
from app.schemas.content import (
    ArenaEventIn,
    ArenaEventRead,
    DrinkRuleIn,
    DrinkRuleRead,
    DuelGameIn,
    DuelGameRead,
    Toggle,
)

router = APIRouter(prefix="/content", tags=["content"])

BUILTIN_DELETE = "Built-in content can be switched off, not deleted (it would come back on the next restart)."


def _crud(path: str, model: type[Base], schema_in: type[BaseModel], schema_read: type[BaseModel], label: str) -> None:
    def list_rows(lang: str | None = None, session: Session = Depends(get_session)):
        q = select(model).order_by(model.custom.desc(), model.id)
        return session.scalars(q.where(model.lang == lang) if lang else q).all()

    def create_row(data: schema_in, session: Session = Depends(get_session)):  # type: ignore[valid-type]
        if session.scalar(select(model.id).where(model.key == data.key, model.lang == data.lang)):
            raise HTTPException(status.HTTP_409_CONFLICT, f"'{data.key}' already exists in '{data.lang}'")
        row = model(**data.model_dump(), custom=True)
        session.add(row)
        session.commit()
        session.refresh(row)
        return row

    def get_row(session: Session, row_id: int):
        row = session.get(model, row_id)
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label} not found")
        return row

    def toggle_row(row_id: int, data: Toggle, session: Session = Depends(get_session)):
        row = get_row(session, row_id)
        row.enabled = data.enabled
        session.commit()
        return row

    def delete_row(row_id: int, session: Session = Depends(get_session)):
        row = get_row(session, row_id)
        if not row.custom:
            raise HTTPException(status.HTTP_409_CONFLICT, BUILTIN_DELETE)
        session.delete(row)
        session.commit()

    router.add_api_route(f"/{path}", list_rows, methods=["GET"], response_model=list[schema_read],
                         summary=f"List {label.lower()}s")
    router.add_api_route(f"/{path}", create_row, methods=["POST"], response_model=schema_read,
                         status_code=status.HTTP_201_CREATED, summary=f"Add your own {label.lower()}")
    router.add_api_route(f"/{path}/{{row_id}}", toggle_row, methods=["PATCH"], response_model=schema_read,
                         summary=f"Switch a {label.lower()} on or off")
    router.add_api_route(f"/{path}/{{row_id}}", delete_row, methods=["DELETE"], status_code=status.HTTP_204_NO_CONTENT,
                         summary=f"Delete one of your own {label.lower()}s")


_crud("duel-games", DuelGame, DuelGameIn, DuelGameRead, "Duel game")
_crud("drink-rules", DrinkRule, DrinkRuleIn, DrinkRuleRead, "Drink rule")
_crud("arena-events", ArenaEvent, ArenaEventIn, ArenaEventRead, "Arena event")
