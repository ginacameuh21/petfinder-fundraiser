"""AI Profile/Poster Writer endpoints — preview gratis + unlock premium (simulasi)."""

from __future__ import annotations

import hashlib
import logging
import uuid
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import Donor, Pet, WriterUnlock
from backend.db.session import get_db
from backend.dependencies import get_scoring_service
from backend.main import limiter
from backend.schemas.writer import WriterPreview, WriterResult, WriterSignals
from backend.services.file_handler import (
    MAX_FILE_SIZE,
    photo_url_for,
    validate_image_magic,
)
from backend.services.labels import urgency_label_from_score
from backend.services.writer import (
    PRICE_MYR,
    TIER,
    content_key,
    generate_copy,
    poster_filename,
    preview_of,
    render_poster,
)
from fastapi import Request

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/writer", tags=["writer"])

_TMP_DIR = Path("data/tmp")


def _save_temp_image(photo: UploadFile) -> Path:
    """Simpan foto unggahan ke `data/tmp/` untuk scoring/poster sementara."""
    content = photo.file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="FILE_TOO_LARGE")
    if photo.content_type not in {"image/jpeg", "image/png"}:
        raise HTTPException(status_code=415, detail="UNSUPPORTED_MEDIA_TYPE")
    ext = validate_image_magic(content)
    _TMP_DIR.mkdir(parents=True, exist_ok=True)
    path = _TMP_DIR / f"{uuid.uuid4().hex}.{ext}"
    path.write_bytes(content)
    return path


def _photo_digest(photo: Optional[UploadFile]) -> Optional[str]:
    if photo is None:
        return None
    try:
        photo.file.seek(0)
        data = photo.file.read()
        photo.file.seek(0)
    except Exception:  # noqa: BLE001
        return None
    return hashlib.sha256(data).hexdigest()


def _pet_dict_from_form(
    name, species, breed, age_months, gender, location,
    shelter_name, medical_condition, days_in_shelter, story, tone,
) -> dict:
    if not name or not name.strip():
        raise HTTPException(status_code=422, detail="MISSING_NAME")
    if species not in {"dog", "cat", "other"}:
        raise HTTPException(status_code=422, detail="INVALID_SPECIES")
    if not story or len(story.strip()) < 20:
        raise HTTPException(status_code=422, detail="STORY_TOO_SHORT")
    return {
        "name": name.strip(),
        "species": species,
        "breed": (breed or "").strip() or None,
        "age_months": age_months,
        "gender": gender or "unknown",
        "location": (location or "").strip() or None,
        "shelter_name": (shelter_name or "the shelter").strip(),
        "medical_condition": medical_condition or "healthy",
        "days_in_shelter": int(days_in_shelter or 0),
        "story": story.strip(),
        "tone": tone or "warm",
    }


def _pet_dict_from_model(pet: Pet) -> dict:
    return {
        "name": pet.name,
        "species": pet.species,
        "breed": pet.breed,
        "age_months": pet.age_months,
        "gender": pet.gender,
        "location": pet.location,
        "shelter_name": pet.shelter_name,
        "medical_condition": pet.medical_condition,
        "days_in_shelter": pet.days_in_shelter,
        "story": pet.story,
        "tone": "warm",
    }


def _signals_from_pet(pet: Pet) -> dict:
    return {
        "urgency_score": pet.urgency_score,
        "emotional_appeal": pet.emotional_appeal,
        "confidence": pet.confidence,
        "urgency_label": urgency_label_from_score(pet.urgency_score),
    }


def _signal_model(request: Request, image_path: Optional[Path], pet: dict) -> dict:
    """Sinyal ML untuk input bebas (best-effort; kosong bila model/foto absen)."""
    if image_path is None:
        return {}
    try:
        service = get_scoring_service(request)
    except Exception:  # noqa: BLE001 — model belum termuat
        return {}
    try:
        scores = service.score_pet(
            image_path=str(image_path),
            story=pet["story"],
            age_months=pet.get("age_months"),
            medical_condition=pet.get("medical_condition", "healthy"),
            days_in_shelter=pet.get("days_in_shelter", 0),
        )
        return {
            "urgency_score": scores.get("urgency_score"),
            "emotional_appeal": scores.get("emotional_appeal"),
            "confidence": scores.get("confidence"),
            "urgency_label": scores.get("urgency_label"),
        }
    except Exception as e:  # noqa: BLE001 — jangan gagalkan generate karena skor
        logger.warning("Writer scoring gagal: %s", e)
        return {}


class _Resolved:
    __slots__ = ("pet", "signals", "source_photo", "pet_row", "temp_photo")

    def __init__(self, pet, signals, source_photo, pet_row, temp_photo):
        self.pet = pet
        self.signals = signals
        self.source_photo = source_photo
        self.pet_row = pet_row
        self.temp_photo = temp_photo


def _resolve_input(
    request: Request,
    db: Session,
    photo: Optional[UploadFile],
    pet_id: Optional[int],
    name, species, breed, age_months, gender, location,
    shelter_name, medical_condition, days_in_shelter, story, tone,
) -> _Resolved:
    temp_photo: Optional[Path] = None
    if pet_id is not None:
        pet_row = db.query(Pet).filter(Pet.id == pet_id).first()
        if pet_row is None:
            raise HTTPException(status_code=404, detail="PET_NOT_FOUND")
        pet = _pet_dict_from_model(pet_row)
        pet["tone"] = tone or "warm"
        signals = _signals_from_pet(pet_row)
        source_photo = Path(settings.UPLOAD_DIR) / Path(pet_row.photo_path).name
        return _Resolved(pet, signals, source_photo, pet_row, temp_photo)

    pet = _pet_dict_from_form(
        name, species, breed, age_months, gender, location,
        shelter_name, medical_condition, days_in_shelter, story, tone,
    )
    if photo is not None:
        temp_photo = _save_temp_image(photo)
        source_photo = temp_photo
    else:
        source_photo = None
    signals = _signal_model(request, source_photo, pet)
    return _Resolved(pet, signals, source_photo, None, temp_photo)


def _cleanup_temp(resolved: _Resolved) -> None:
    if resolved.temp_photo is not None:
        try:
            resolved.temp_photo.unlink(missing_ok=True)
        except OSError:
            pass


@router.post("/preview", response_model=WriterPreview)
@limiter.limit("30/minute")
def writer_preview(
    request: Request,
    photo: Optional[UploadFile] = File(None),
    pet_id: Optional[int] = Form(None),
    name: Optional[str] = Form(None),
    species: Optional[Literal["dog", "cat", "other"]] = Form(None),
    breed: Optional[str] = Form(None),
    age_months: Optional[int] = Form(None, ge=0),
    gender: Optional[Literal["male", "female", "unknown"]] = Form(None),
    location: Optional[str] = Form(None),
    shelter_name: Optional[str] = Form(None),
    medical_condition: Optional[Literal["healthy", "injured", "critical"]] = Form(None),
    days_in_shelter: Optional[int] = Form(None, ge=0),
    story: Optional[str] = Form(None),
    tone: Optional[str] = Form(None),
    db: Session = Depends(get_db),
) -> WriterPreview:
    """Preview GRATIS: headline + cuplikan + hashtag (sisa terkunci)."""
    resolved = _resolve_input(
        request, db, photo, pet_id, name, species, breed, age_months, gender,
        location, shelter_name, medical_condition, days_in_shelter, story, tone,
    )
    try:
        copy = generate_copy(resolved.pet, resolved.signals)
        preview = preview_of(copy, price_myr=PRICE_MYR)
    finally:
        _cleanup_temp(resolved)

    return WriterPreview(
        headline=preview["headline"],
        teaser=preview["teaser"],
        hashtags=preview["hashtags"],
        signals=WriterSignals(**{
            k: resolved.signals.get(k)
            for k in ("urgency_label", "urgency_score", "emotional_appeal", "confidence")
        }),
        tone=preview["tone"],
        price_myr=PRICE_MYR,
        locked=True,
    )


@router.post("/generate", response_model=WriterResult)
@limiter.limit("10/minute")
def writer_generate(
    request: Request,
    donor_id: int = Form(..., ge=1),
    photo: Optional[UploadFile] = File(None),
    pet_id: Optional[int] = Form(None),
    name: Optional[str] = Form(None),
    species: Optional[Literal["dog", "cat", "other"]] = Form(None),
    breed: Optional[str] = Form(None),
    age_months: Optional[int] = Form(None, ge=0),
    gender: Optional[Literal["male", "female", "unknown"]] = Form(None),
    location: Optional[str] = Form(None),
    shelter_name: Optional[str] = Form(None),
    medical_condition: Optional[Literal["healthy", "injured", "critical"]] = Form(None),
    days_in_shelter: Optional[int] = Form(None, ge=0),
    story: Optional[str] = Form(None),
    tone: Optional[str] = Form(None),
    db: Session = Depends(get_db),
) -> WriterResult:
    """PREMIUM: unlock (micro-payment SIMULASI RM2) → copy penuh + poster PNG.

    Idempoten: donatur yang sama tidak dikenai biaya dua kali untuk konten sama.
    """
    if db.query(Donor).filter(Donor.id == donor_id).first() is None:
        raise HTTPException(status_code=404, detail="DONOR_NOT_FOUND")

    digest = _photo_digest(photo)
    resolved = _resolve_input(
        request, db, photo, pet_id, name, species, breed, age_months, gender,
        location, shelter_name, medical_condition, days_in_shelter, story, tone,
    )
    try:
        copy = generate_copy(resolved.pet, resolved.signals)
        fields = {
            "name": resolved.pet.get("name"),
            "species": resolved.pet.get("species"),
            "story": resolved.pet.get("story"),
        }
        key = content_key(
            resolved.pet_row.id if resolved.pet_row is not None else None,
            fields,
            digest,
        )

        existing = (
            db.query(WriterUnlock)
            .filter(
                WriterUnlock.donor_id == donor_id,
                WriterUnlock.content_key == key,
            )
            .first()
        )

        if existing is not None:
            already = True
            amount = 0.0
            receipt_id = existing.id
            poster_name = existing.poster_path
            poster_file = (
                Path(settings.UPLOAD_DIR) / poster_name if poster_name else None
            )
            if poster_file is None or not poster_file.is_file():
                poster_name = poster_filename(key)
                poster_file = Path(settings.UPLOAD_DIR) / poster_name
                render_poster(poster_file, resolved.pet, copy, resolved.source_photo)
                existing.poster_path = poster_name
                db.commit()
        else:
            poster_name = poster_filename(key)
            render_poster(
                Path(settings.UPLOAD_DIR) / poster_name,
                resolved.pet,
                copy,
                resolved.source_photo,
            )
            record = WriterUnlock(
                donor_id=donor_id,
                pet_id=resolved.pet_row.id if resolved.pet_row is not None else None,
                content_key=key,
                tier=TIER,
                amount_myr=PRICE_MYR,
                status="paid",
                poster_path=poster_name,
            )
            db.add(record)
            db.commit()
            db.refresh(record)
            already = False
            amount = PRICE_MYR
            receipt_id = record.id

        return WriterResult(
            headline=copy["headline"],
            description=copy["description"],
            social_post=copy["social_post"],
            hashtags=copy["hashtags"],
            signals=WriterSignals(**{
                k: resolved.signals.get(k)
                for k in ("urgency_label", "urgency_score", "emotional_appeal", "confidence")
            }),
            poster_url=photo_url_for(poster_name) if poster_name else None,
            receipt_id=receipt_id,
            amount_myr=amount,
            already_unlocked=already,
            price_myr=PRICE_MYR,
        )
    finally:
        _cleanup_temp(resolved)
