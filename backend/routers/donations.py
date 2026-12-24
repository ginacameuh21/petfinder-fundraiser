"""Donations endpoints — create, list, detail (E-09, E-10, E-11)."""

import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import Donation, Donor, Pet
from backend.db.session import get_db
from backend.main import limiter
from backend.schemas.donations import (
    DonationCreate,
    DonationListResponse,
    DonationResponse,
)
from backend.services.fx import convert_to_myr
from backend.services.ledger import (
    on_donation_created,
    refund_donation,
    release_donation,
)
from backend.services.safeguards import record_donor_donation

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/donations", tags=["donations"])


def _donation_to_response(donation: Donation) -> DonationResponse:
    return DonationResponse(
        id=donation.id,
        pet_id=donation.pet_id,
        donor_id=donation.donor_id,
        amount=donation.amount,
        currency=donation.currency,
        payment_method=donation.payment_method,
        status=donation.status,
        is_simulated=bool(donation.is_simulated),
        escrow_mode=settings.ESCROW_MODE,
        note=donation.note,
        created_at=donation.created_at,
        updated_at=donation.updated_at,
        tx_hash=donation.tx_hash,
        btc_address=donation.btc_address,
        original_currency=donation.original_currency,
        original_amount=donation.original_amount,
        fx_rate=donation.fx_rate,
    )


@router.post("", status_code=201, response_model=DonationResponse)
@limiter.limit("10/minute")
def create_donation(
    request: Request,
    payload: DonationCreate, db: Session = Depends(get_db)
) -> DonationResponse:
    """E-09: buat micro-donation. State akhir ditentukan LedgerService (sinkron)."""
    if payload.payment_method == "btc_sim":
        # BTC punya endpoint khusus (E-14) — hindari jalur duplikat.
        raise HTTPException(status_code=400, detail="BTC_DONATIONS_USE_E14")

    # Donasi bisa diisi dalam mata uang asing → konversi ke MYR memakai kurs yang
    # berlaku SAAT INI; `amount`/`currency` di DB selalu basis MYR agar ledger dan
    # progres donasi tetap konsisten.
    fx = convert_to_myr(payload.amount, payload.currency)
    amount_myr = fx["amount_myr"]
    if not (1.0 <= amount_myr <= 5.0):
        raise HTTPException(status_code=422, detail="AMOUNT_OUT_OF_RANGE")

    pet = db.query(Pet).filter(Pet.id == payload.pet_id).first()
    if pet is None:
        raise HTTPException(status_code=404, detail="PET_NOT_FOUND")

    donor = db.query(Donor).filter(Donor.id == payload.donor_id).first()
    if donor is None:
        raise HTTPException(status_code=404, detail="DONOR_NOT_FOUND")

    if pet.status == "funded":
        raise HTTPException(status_code=409, detail="PET_ALREADY_FUNDED")

    donation = Donation(
        pet_id=payload.pet_id,
        donor_id=payload.donor_id,
        amount=amount_myr,
        currency="MYR",  # wallet → MYR
        payment_method="wallet",
        status="pending",  # transisi terjadi di on_donation_created
        is_simulated=1,
        note=payload.note,
        created_at=datetime.now(timezone.utc).isoformat(),
        original_currency=fx["original_currency"],
        original_amount=fx["original_amount"],
        fx_rate=fx["fx_rate"],
    )
    db.add(donation)
    db.flush()  # dapatkan donation.id

    donation = on_donation_created(db, donation)
    db.commit()
    db.refresh(donation)
    logger.info("Donation created: id=%s pet=%s status=%s", donation.id, pet.id, donation.status)

    # Fraud heuristic (§9.3): velocity > 5 donasi/jam → tandai di log untuk review admin.
    if record_donor_donation(donation.donor_id):
        logger.warning(
            "Donation %s flagged (velocity): donor=%s", donation.id, donation.donor_id
        )

    return _donation_to_response(donation)


@router.get("", response_model=DonationListResponse)
def list_donations(
    pet_id: Optional[int] = Query(None),
    donor_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> DonationListResponse:
    """E-10: daftar donasi + filter."""
    query = db.query(Donation)
    if pet_id is not None:
        query = query.filter(Donation.pet_id == pet_id)
    if donor_id is not None:
        query = query.filter(Donation.donor_id == donor_id)
    if status:
        query = query.filter(Donation.status == status)

    total = query.count()
    items = (
        query.order_by(Donation.created_at.desc()).offset(offset).limit(limit).all()
    )
    return DonationListResponse(total=total, items=[_donation_to_response(d) for d in items])


@router.get("/{donation_id}", response_model=DonationResponse)
def get_donation(donation_id: int, db: Session = Depends(get_db)) -> DonationResponse:
    """E-11: detail donasi."""
    donation = db.query(Donation).filter(Donation.id == donation_id).first()
    if donation is None:
        raise HTTPException(status_code=404, detail="DONATION_NOT_FOUND")
    return _donation_to_response(donation)


@router.post("/{donation_id}/escrow/release", response_model=DonationResponse)
def release_donation_endpoint(
    donation_id: int, db: Session = Depends(get_db)
) -> DonationResponse:
    """E-12: held → released. Otomatis recompute + auto-funded check."""
    donation = release_donation(db, donation_id)
    return _donation_to_response(donation)


@router.post("/{donation_id}/escrow/refund", response_model=DonationResponse)
def refund_donation_endpoint(
    donation_id: int, db: Session = Depends(get_db)
) -> DonationResponse:
    """E-13: held/confirmed → refunded. Recompute (refunded bukan final)."""
    donation = refund_donation(db, donation_id)
    return _donation_to_response(donation)
