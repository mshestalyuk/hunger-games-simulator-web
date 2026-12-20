import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.models import Participant, Tribute
from app.schemas.tribute import TributeCreate, TributeRead, TributeUpdate

router = APIRouter(prefix="/tributes", tags=["tributes"])

ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}


def _get_or_404(session: Session, tribute_id: int) -> Tribute:
    tribute = session.get(Tribute, tribute_id)
    if tribute is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tribute not found")
    return tribute


@router.get("", response_model=list[TributeRead])
def list_tributes(session: Session = Depends(get_session)):
    return session.scalars(select(Tribute).order_by(Tribute.district, Tribute.name)).all()


@router.post("", response_model=TributeRead, status_code=status.HTTP_201_CREATED)
def create_tribute(data: TributeCreate, session: Session = Depends(get_session)):
    tribute = Tribute(**data.model_dump())
    session.add(tribute)
    session.commit()
    session.refresh(tribute)
    return tribute


@router.get("/{tribute_id}", response_model=TributeRead)
def get_tribute(tribute_id: int, session: Session = Depends(get_session)):
    return _get_or_404(session, tribute_id)


@router.patch("/{tribute_id}", response_model=TributeRead)
def update_tribute(tribute_id: int, data: TributeUpdate, session: Session = Depends(get_session)):
    tribute = _get_or_404(session, tribute_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(tribute, field, value)
    session.commit()
    session.refresh(tribute)
    return tribute


@router.delete("/{tribute_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tribute(tribute_id: int, session: Session = Depends(get_session)):
    tribute = _get_or_404(session, tribute_id)
    in_game = session.scalar(select(Participant.id).where(Participant.tribute_id == tribute_id).limit(1))
    if in_game is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Tribute has taken part in a game and can't be deleted")
    session.delete(tribute)
    session.commit()


@router.post("/{tribute_id}/photo", response_model=TributeRead)
async def upload_photo(tribute_id: int, file: UploadFile, session: Session = Depends(get_session)):
    settings = get_settings()
    tribute = _get_or_404(session, tribute_id)
    ext = ALLOWED_IMAGE_TYPES.get(file.content_type or "")
    if ext is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Upload a JPEG, PNG, WEBP or GIF image")
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Max {settings.max_upload_mb} MB")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    (upload_dir / filename).write_bytes(data)

    if tribute.photo_path:  # replace old photo
        (upload_dir / tribute.photo_path).unlink(missing_ok=True)
    tribute.photo_path = filename
    session.commit()
    session.refresh(tribute)
    return tribute
