"""Donors endpoints — registration + profile (E-06, E-07)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db.models import Donation, Donor
from backend.db.session import get_db
from backend.schemas.donors import DonorCreate, DonorResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/donors", tags=["donors"])


def _to_response(donor: Donor, donation_count: int | None = None) -> DonorResponse:
    return DonorResponse(
        id=donor.id,
        name=donor.name,
        email=donor.email,
        preferred_species=donor.preferred_species,
        preferred_cause=donor.preferred_cause,
        total_donated=donor.total_donated,
        created_at=donor.created_at,
        donation_count=donation_count,
    )


@router.post("", status_code=201, response_model=DonorResponse)
def create_donor(payload: DonorCreate, db: Session = Depends(get_db)) -> DonorResponse:
    """E-06: registrasi donatur. 409 bila email sudah terdaftar."""
    existing = db.query(Donor).filter(Donor.email == payload.email).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="EMAIL_ALREADY_EXISTS")

    donor = Donor(
        name=payload.name,
        email=payload.email,
        preferred_species=payload.preferred_species,
        preferred_cause=payload.preferred_cause,
    )
    db.add(donor)
    db.commit()
    db.refresh(donor)
    logger.info("Donor created: id=%s email=%s", donor.id, donor.email)
    return _to_response(donor, donation_count=0)


@router.get("/{donor_id}", response_model=DonorResponse)
def get_donor(donor_id: int, db: Session = Depends(get_db)) -> DonorResponse:
    """E-07: profil donatur + jumlah donasi."""
    donor = db.query(Donor).filter(Donor.id == donor_id).first()
    if donor is None:
        raise HTTPException(status_code=404, detail="DONOR_NOT_FOUND")

    donation_count = db.query(Donation).filter(Donation.donor_id == donor_id).count()
    return _to_response(donor, donation_count=donation_count)
