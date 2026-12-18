"""Pets endpoints — upload, list, detail, re-score (E-02..E-05)."""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import Pet
from backend.db.session import get_db
from backend.dependencies import get_scoring_service
from backend.main import limiter
from backend.schemas.pets import PetListResponse, PetResponse
from backend.schemas.score import ScoreResponse
from backend.services.file_handler import photo_url_for, save_upload
from backend.services.labels import is_indicative_from_confidence, urgency_label_from_score

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/pets", tags=["pets"])

SCORE_VERSION = "v1.0"
SORTABLE = {"urgency_score", "emotional_appeal", "created_at"}


class RescoreRequest(BaseModel):
    """Body opsional E-05 — bila `story` diisi, cerita diperbarui sebelum re-score."""

    story: Optional[str] = None


def _pet_to_response(
    pet: Pet, warning: str | None = None, message: str | None = None
) -> PetResponse:
    return PetResponse(
        id=pet.id,
        name=pet.name,
        species=pet.species,
        breed=pet.breed,
        age_months=pet.age_months,
        gender=pet.gender,
        location=pet.location,
        story=pet.story,
        photo_url=photo_url_for(Path(pet.photo_path).name),
        shelter_name=pet.shelter_name,
        shelter_contact=pet.shelter_contact,
        medical_condition=pet.medical_condition,
        days_in_shelter=pet.days_in_shelter,
        target_amount=pet.target_amount,
        raised_amount=pet.raised_amount,
        urgency_score=pet.urgency_score,
        emotional_appeal=pet.emotional_appeal,
        confidence=pet.confidence,
        urgency_label=urgency_label_from_score(pet.urgency_score),
        is_indicative=(
            is_indicative_from_confidence(pet.confidence)
            if pet.confidence is not None
            else True
        ),
        score_version=pet.score_version,
        status=pet.status,
        created_at=pet.created_at,
        updated_at=pet.updated_at,
        warning=warning,
        message=message,
    )


@router.post("", status_code=201, response_model=PetResponse)
@limiter.limit("10/minute")
def create_pet(
    request: Request,
    name: str = Form(...),
    species: Literal["dog", "cat", "other"] = Form(...),
    story: str = Form(..., min_length=20, max_length=2000),
    shelter_name: str = Form(...),
    photo: UploadFile = File(...),
    breed: Optional[str] = Form(None),
    age_months: Optional[int] = Form(None, ge=0),
    gender: Literal["male", "female", "unknown"] = Form("unknown"),
    location: Optional[str] = Form(None),
    medical_condition: Literal["healthy", "injured", "critical"] = Form("healthy"),
    days_in_shelter: int = Form(0, ge=0),
    target_amount: float = Form(0.0, ge=0),
    shelter_contact: Optional[str] = Form(None),
    db: Session = Depends(get_db),
) -> PetResponse:
    """E-02: upload hewan (multipart) + scoring. SELALU 201 (K4: warning bila model absen)."""
    filename = save_upload(photo, Path(settings.UPLOAD_DIR))

    pet = Pet(
        name=name,
        species=species,
        breed=breed,
        age_months=age_months,
        gender=gender,
        location=location,
        story=story,
        photo_path=filename,
        shelter_name=shelter_name,
        shelter_contact=shelter_contact,
        medical_condition=medical_condition,
        days_in_shelter=days_in_shelter,
        target_amount=target_amount,
        status="available",
    )
    db.add(pet)
    db.commit()
    db.refresh(pet)

    warning: str | None = None
    message: str | None = None
    try:
        scoring_service = get_scoring_service(request)
        scores = scoring_service.score_pet(
            image_path=str(Path(settings.UPLOAD_DIR) / filename),
            story=story,
            age_months=age_months,
            medical_condition=medical_condition,
            days_in_shelter=days_in_shelter,
        )
        pet.urgency_score = scores["urgency_score"]
        pet.emotional_appeal = scores["emotional_appeal"]
        pet.confidence = scores["confidence"]
        pet.score_version = SCORE_VERSION
        db.commit()
        db.refresh(pet)
    except Exception as e:  # noqa: BLE001 — record tetap dibuat; skor pending (architecture §E-02)
        logger.warning("Scoring failed for pet %s: %s", pet.id, e)
        db.commit()
        warning = "MODEL_UNAVAILABLE"
        message = (
            f"Pet created; scores pending. Re-score via POST /api/pets/{pet.id}/score"
        )

    return _pet_to_response(pet, warning=warning, message=message)


@router.get("", response_model=PetListResponse)
def list_pets(
    species: Optional[str] = Query(None),
    status: str = Query("available"),
    shelter_name: Optional[str] = Query(None),
    min_urgency: Optional[float] = Query(None),
    max_urgency: Optional[float] = Query(None),
    location: Optional[str] = Query(None),
    sort: str = Query("urgency_score"),
    order: str = Query("desc"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> PetListResponse:
    """E-03: katalog hewan dengan filter, sort, dan paginasi."""
    query = db.query(Pet)
    if species:
        query = query.filter(Pet.species == species)
    if status:
        query = query.filter(Pet.status == status)
    if shelter_name:
        query = query.filter(Pet.shelter_name == shelter_name)
    if min_urgency is not None:
        query = query.filter(Pet.urgency_score >= min_urgency)
    if max_urgency is not None:
        query = query.filter(Pet.urgency_score <= max_urgency)
    if location:
        query = query.filter(Pet.location == location)

    total = query.count()

    sort_col = getattr(Pet, sort) if sort in SORTABLE else Pet.urgency_score
    query = query.order_by(sort_col.desc() if order == "desc" else sort_col.asc())

    pets = query.offset(offset).limit(limit).all()
    return PetListResponse(total=total, items=[_pet_to_response(p) for p in pets])


@router.get("/{pet_id}", response_model=PetResponse)
def get_pet(pet_id: int, db: Session = Depends(get_db)) -> PetResponse:
    """E-04: detail hewan lengkap."""
    pet = db.query(Pet).filter(Pet.id == pet_id).first()
    if pet is None:
        raise HTTPException(status_code=404, detail="PET_NOT_FOUND")
    return _pet_to_response(pet)


@router.post("/{pet_id}/score", response_model=ScoreResponse)
@limiter.limit("10/minute")
def rescore_pet(
    pet_id: int,
    request: Request,
    payload: Optional[RescoreRequest] = None,
    db: Session = Depends(get_db),
) -> ScoreResponse:
    """E-05: re-score manual. 503 bila model tidak tersedia (hanya operasi ini yang gagal)."""
    pet = db.query(Pet).filter(Pet.id == pet_id).first()
    if pet is None:
        raise HTTPException(status_code=404, detail="PET_NOT_FOUND")

    if payload and payload.story:
        pet.story = payload.story

    try:
        scoring_service = get_scoring_service(request)
        scores = scoring_service.score_pet(
            image_path=str(Path(settings.UPLOAD_DIR) / Path(pet.photo_path).name),
            story=pet.story,
            age_months=pet.age_months,
            medical_condition=pet.medical_condition,
            days_in_shelter=pet.days_in_shelter,
        )
    except Exception as e:  # noqa: BLE001 — architecture §E-05: 503 valid di sini
        logger.warning("Re-score failed for pet %s: %s", pet_id, e)
        raise HTTPException(status_code=503, detail="MODEL_UNAVAILABLE")

    pet.urgency_score = scores["urgency_score"]
    pet.emotional_appeal = scores["emotional_appeal"]
    pet.confidence = scores["confidence"]
    pet.score_version = SCORE_VERSION
    pet.updated_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    db.refresh(pet)

    return ScoreResponse(
        pet_id=pet.id,
        urgency_score=pet.urgency_score,
        emotional_appeal=pet.emotional_appeal,
        confidence=pet.confidence,
        urgency_label=urgency_label_from_score(pet.urgency_score),
        is_indicative=is_indicative_from_confidence(pet.confidence),
        score_version=pet.score_version,
    )
