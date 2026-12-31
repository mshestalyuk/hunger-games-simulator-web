from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import EventTemplate, PartyTask
from app.schemas.content import EventTemplateIn, EventTemplateRead, EventToggle, PartyTaskIn, PartyTaskRead

router = APIRouter(prefix="/content", tags=["content"])

BUILTIN_DELETE = "Built-in content can be switched off, not deleted (it would come back on the next restart)."


# ---- events -----------------------------------------------------------------------

@router.get("/events", response_model=list[EventTemplateRead])
def list_events(lang: str | None = None, session: Session = Depends(get_session)):
    q = select(EventTemplate).order_by(EventTemplate.custom.desc(), EventTemplate.title)
    return session.scalars(q.where(EventTemplate.lang == lang) if lang else q).all()


@router.post("/events", response_model=EventTemplateRead, status_code=status.HTTP_201_CREATED)
def create_event(data: EventTemplateIn, session: Session = Depends(get_session)):
    """Add your own event. The body uses the same format as app/seed/events.py."""
    if session.scalar(select(EventTemplate.id).where(EventTemplate.key == data.key, EventTemplate.lang == data.lang)):
        raise HTTPException(status.HTTP_409_CONFLICT, f"An event with key '{data.key}' already exists in '{data.lang}'")
    event = EventTemplate(**data.model_dump(), custom=True)
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


@router.patch("/events/{event_id}", response_model=EventTemplateRead)
def toggle_event(event_id: int, data: EventToggle, session: Session = Depends(get_session)):
    event = session.get(EventTemplate, event_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found")
    event.enabled = data.enabled
    session.commit()
    return event


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: int, session: Session = Depends(get_session)):
    event = session.get(EventTemplate, event_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found")
    if not event.custom:
        raise HTTPException(status.HTTP_409_CONFLICT, BUILTIN_DELETE)
    session.delete(event)
    session.commit()


# ---- party tasks (challenges, dares, toasts) ----------------------------------------

@router.get("/tasks", response_model=list[PartyTaskRead])
def list_tasks(lang: str | None = None, session: Session = Depends(get_session)):
    q = select(PartyTask).order_by(PartyTask.kind, PartyTask.custom.desc(), PartyTask.id)
    return session.scalars(q.where(PartyTask.lang == lang) if lang else q).all()


@router.post("/tasks", response_model=PartyTaskRead, status_code=status.HTTP_201_CREATED)
def create_task(data: PartyTaskIn, session: Session = Depends(get_session)):
    task = PartyTask(**data.model_dump(), custom=True)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@router.patch("/tasks/{task_id}", response_model=PartyTaskRead)
def toggle_task(task_id: int, data: EventToggle, session: Session = Depends(get_session)):
    task = session.get(PartyTask, task_id)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    task.enabled = data.enabled
    session.commit()
    return task


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, session: Session = Depends(get_session)):
    task = session.get(PartyTask, task_id)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    if not task.custom:
        raise HTTPException(status.HTTP_409_CONFLICT, BUILTIN_DELETE)
    session.delete(task)
    session.commit()
