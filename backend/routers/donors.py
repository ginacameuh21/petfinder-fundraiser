"""Donors endpoints — registrasi, login, reset password, profil (E-06, E-07)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.db.models import Donation, Donor
from backend.db.session import get_db
from backend.schemas.donors import (
    DonorCreate,
    DonorLeaderboardEntry,
    DonorLeaderboardResponse,
    DonorLogin,
    DonorPasswordReset,
    DonorResponse,
)
from backend.services.gamification import donor_gamification, leaderboard
from backend.services.security import hash_password, verify_password

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/donors", tags=["donors"])


def _to_response(
    donor: Donor,
    donation_count: int | None = None,
    gamification: dict | None = None,
) -> DonorResponse:
    gam = gamification or {}
    return DonorResponse(
        id=donor.id,
        name=donor.name,
        email=donor.email,
        preferred_species=donor.preferred_species,
        preferred_cause=donor.preferred_cause,
        total_donated=donor.total_donated,
        created_at=donor.created_at,
        donation_count=donation_count,
        points=gam.get("points", 0),
        engagement_points=gam.get("engagement_points", 0),
        stars=gam.get("stars", 0),
        level_label=gam.get("level_label"),
        counted_donations=gam.get("counted_donations"),
        next_star_points=gam.get("next_star_points"),
        next_level_label=gam.get("next_level_label"),
        star_progress=gam.get("star_progress", 0.0),
    )


def _find_by_email(db: Session, email: str) -> Donor | None:
    """Cari donor berdasarkan email (case-insensitive)."""
    return (
        db.query(Donor)
        .filter(func.lower(Donor.email) == email.strip().lower())
        .first()
    )


@router.post("", status_code=201, response_model=DonorResponse)
def create_donor(payload: DonorCreate, db: Session = Depends(get_db)) -> DonorResponse:
    """E-06: registrasi donatur. 409 bila email sudah terdaftar."""
    existing = _find_by_email(db, payload.email)
    if existing is not None:
        raise HTTPException(status_code=409, detail="EMAIL_ALREADY_EXISTS")

    donor = Donor(
        name=payload.name,
        email=payload.email.strip(),
        password_hash=hash_password(payload.password) if payload.password else None,
        preferred_species=payload.preferred_species,
        preferred_cause=payload.preferred_cause,
    )
    db.add(donor)
    db.commit()
    db.refresh(donor)
    logger.info("Donor created: id=%s email=%s", donor.id, donor.email)
    return _to_response(donor, donation_count=0)


@router.post("/login", response_model=DonorResponse)
def login_donor(payload: DonorLogin, db: Session = Depends(get_db)) -> DonorResponse:
    """Login donatur dengan email + password. 404/401 bila gagal."""
    donor = _find_by_email(db, payload.email)
    if donor is None:
        raise HTTPException(status_code=404, detail="DONOR_NOT_FOUND")
    if not donor.password_hash:
        raise HTTPException(status_code=401, detail="NO_PASSWORD_SET")
    if not verify_password(payload.password, donor.password_hash):
        raise HTTPException(status_code=401, detail="INVALID_PASSWORD")

    donation_count = (
        db.query(Donation).filter(Donation.donor_id == donor.id).count()
    )
    return _to_response(
        donor,
        donation_count=donation_count,
        gamification=donor_gamification(db, donor.id),
    )


@router.post("/reset-password", response_model=DonorResponse)
def reset_password(
    payload: DonorPasswordReset, db: Session = Depends(get_db)
) -> DonorResponse:
    """Reset password donatur (mode demo: tanpa verifikasi email)."""
    donor = _find_by_email(db, payload.email)
    if donor is None:
        raise HTTPException(status_code=404, detail="DONOR_NOT_FOUND")

    donor.password_hash = hash_password(payload.new_password)
    db.commit()
    db.refresh(donor)
    logger.info("Donor password reset: id=%s email=%s", donor.id, donor.email)
    return _to_response(donor)


@router.get("/leaderboard", response_model=DonorLeaderboardResponse)
def get_leaderboard(
    limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)
) -> DonorLeaderboardResponse:
    """Papan peringkat donatur berdasarkan poin (hanya donasi terhitung)."""
    items = [DonorLeaderboardEntry(**entry) for entry in leaderboard(db, limit)]
    return DonorLeaderboardResponse(items=items)


@router.get("/{donor_id}", response_model=DonorResponse)
def get_donor(donor_id: int, db: Session = Depends(get_db)) -> DonorResponse:
    """E-07: profil donatur + jumlah donasi + gamifikasi."""
    donor = db.query(Donor).filter(Donor.id == donor_id).first()
    if donor is None:
        raise HTTPException(status_code=404, detail="DONOR_NOT_FOUND")

    donation_count = db.query(Donation).filter(Donation.donor_id == donor_id).count()
    return _to_response(
        donor,
        donation_count=donation_count,
        gamification=donor_gamification(db, donor_id),
    )
