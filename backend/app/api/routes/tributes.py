import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.models import STATS, Game, Participant, Tribute
from app.profiling import Profile, Profiler, ProfileInput, get_profiler
from app.schemas.tribute import (
    ProfilePreviewRequest,
    ProfileRead,
    TributeBulkCreate,
    TributeCreate,
    TributeRead,
    TributeUpdate,
)

router = APIRouter(prefix="/tributes", tags=["tributes"])

ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
PROFILE_FIELDS = {"bio", "age", "height_cm", "gender"}  # changing any of these regenerates stats


def _get_or_404(session: Session, tribute_id: int) -> Tribute:
    tribute = session.get(Tribute, tribute_id)
    if tribute is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tribute not found")
    return tribute


def _apply_profile(tribute: Tribute, profile: Profile) -> None:
    for stat in STATS:
        setattr(tribute, stat, profile.stats[stat])
    tribute.skills = profile.skills
    tribute.profile_source = profile.source
    tribute.profile_notes = profile.notes


def _profile_for(tribute: Tribute, profiler: Profiler) -> Profile:
    return profiler.analyze(ProfileInput(bio=tribute.bio, age=tribute.age,
                                         height_cm=tribute.height_cm, gender=tribute.gender))


@router.get("", response_model=list[TributeRead])
def list_tributes(session: Session = Depends(get_session)):
    return session.scalars(select(Tribute).order_by(Tribute.name)).all()


@router.post("/profile-preview", response_model=ProfileRead)
def preview_profile(data: ProfilePreviewRequest, profiler: Profiler = Depends(get_profiler)):
    """See what stats a bio would produce, without saving anything."""
    p = profiler.analyze(ProfileInput(**data.model_dump()))
    return ProfileRead(**p.stats, skills=p.skills, profile_source=p.source, profile_notes=p.notes)


@router.post("/bulk", response_model=list[TributeRead], status_code=status.HTTP_201_CREATED)
def create_tributes(data: TributeBulkCreate, session: Session = Depends(get_session),
                    profiler: Profiler = Depends(get_profiler)):
    """Add several tributes at once (all or nothing)."""
    tributes = []
    for item in data.tributes:
        tribute = Tribute(**item.model_dump())
        _apply_profile(tribute, _profile_for(tribute, profiler))
        session.add(tribute)
        tributes.append(tribute)
    session.commit()
    for t in tributes:
        session.refresh(t)
    return tributes


@router.delete("", status_code=status.HTTP_200_OK)
def delete_all_tributes(with_games: bool = False, session: Session = Depends(get_session)):
    """Delete every tribute. Tributes that took part in games need with_games=true, which deletes
    all games too (history included). Returns what was deleted."""
    if session.scalar(select(Participant.id).limit(1)) is not None and not with_games:
        raise HTTPException(status.HTTP_409_CONFLICT, "Some tributes have taken part in games: pass with_games=true to delete the games too")
    games = session.scalars(select(Game)).all() if with_games else []
    for g in games:
        session.delete(g)
    session.flush()
    tributes = session.scalars(select(Tribute)).all()
    for t in tributes:
        _remove_photo(t)
        session.delete(t)
    session.commit()
    return {"tributes": len(tributes), "games": len(games)}


def _remove_photo(tribute: Tribute) -> None:
    if tribute.photo_path:
        (Path(get_settings().upload_dir) / tribute.photo_path).unlink(missing_ok=True)


@router.post("", response_model=TributeRead, status_code=status.HTTP_201_CREATED)
def create_tribute(data: TributeCreate, session: Session = Depends(get_session),
                   profiler: Profiler = Depends(get_profiler)):
    tribute = Tribute(**data.model_dump())
    _apply_profile(tribute, _profile_for(tribute, profiler))
    session.add(tribute)
    session.commit()
    session.refresh(tribute)
    return tribute


@router.get("/{tribute_id}", response_model=TributeRead)
def get_tribute(tribute_id: int, session: Session = Depends(get_session)):
    return _get_or_404(session, tribute_id)


@router.patch("/{tribute_id}", response_model=TributeRead)
def update_tribute(tribute_id: int, data: TributeUpdate, session: Session = Depends(get_session),
                   profiler: Profiler = Depends(get_profiler)):
    tribute = _get_or_404(session, tribute_id)
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(tribute, field, value)
    if PROFILE_FIELDS & changes.keys():
        _apply_profile(tribute, _profile_for(tribute, profiler))
    session.commit()
    session.refresh(tribute)
    return tribute


@router.post("/{tribute_id}/regenerate", response_model=TributeRead)
def regenerate_profile(tribute_id: int, session: Session = Depends(get_session),
                       profiler: Profiler = Depends(get_profiler)):
    """Re-run profiling, e.g. after switching from keyword rules to Claude."""
    tribute = _get_or_404(session, tribute_id)
    _apply_profile(tribute, _profile_for(tribute, profiler))
    session.commit()
    session.refresh(tribute)
    return tribute


@router.delete("/{tribute_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tribute(tribute_id: int, with_games: bool = False, session: Session = Depends(get_session)):
    """A tribute who took part in games can only be deleted together with those games (with_games=true)."""
    tribute = _get_or_404(session, tribute_id)
    game_ids = set(session.scalars(select(Participant.game_id).where(Participant.tribute_id == tribute_id)))
    if game_ids and not with_games:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Tribute has taken part in {len(game_ids)} game(s): pass with_games=true to delete them too")
    for g in session.scalars(select(Game).where(Game.id.in_(game_ids))):
        session.delete(g)
    session.flush()
    _remove_photo(tribute)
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
