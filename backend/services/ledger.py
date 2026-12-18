"""LedgerService — F4: full escrow state machine + auto-funded.

Semua recompute dihitung ulang dari ledger (SUM), bukan increment manual,
sehingga idempoten (architecture §5.2/P4).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import Donation, Donor, Pet

logger = logging.getLogger(__name__)


def final_statuses() -> set[str]:
    """Status yang dihitung sebagai 'final' untuk raised_amount/total_donated.

    - ESCROW_MODE=true  → {'released'}
    - ESCROW_MODE=false → {'confirmed'}
    """
    if settings.ESCROW_MODE:
        return {"released"}
    return {"confirmed"}


def recompute_pet_raised(db: Session, pet_id: int) -> float:
    """SUM donasi final untuk pet ini → update pets.raised_amount. Caller harus commit."""
    statuses = final_statuses()
    total = (
        db.query(func.coalesce(func.sum(Donation.amount), 0.0))
        .filter(Donation.pet_id == pet_id, Donation.status.in_(statuses))
        .scalar()
        or 0.0
    )

    pet = db.query(Pet).filter(Pet.id == pet_id).first()
    if pet is not None:
        pet.raised_amount = float(total)
        pet.updated_at = datetime.now(timezone.utc).isoformat()
        logger.info("recompute_pet_raised: pet %s -> raised=%s", pet_id, pet.raised_amount)
    return float(total)


def recompute_donor_total(db: Session, donor_id: int) -> float:
    """SUM donasi final untuk donatur ini → update donors.total_donated. Caller harus commit."""
    statuses = final_statuses()
    total = (
        db.query(func.coalesce(func.sum(Donation.amount), 0.0))
        .filter(Donation.donor_id == donor_id, Donation.status.in_(statuses))
        .scalar()
        or 0.0
    )

    donor = db.query(Donor).filter(Donor.id == donor_id).first()
    if donor is not None:
        donor.total_donated = float(total)
        logger.info(
            "recompute_donor_total: donor %s -> total=%s", donor_id, donor.total_donated
        )
    return float(total)


def on_donation_created(db: Session, donation: Donation) -> Donation:
    """Dipanggil tepat setelah insert donasi. Menangani transisi status awal.

    Per architecture §5.1:
    - pending → confirmed: otomatis (wallet)
    - confirmed → held: otomatis bila ESCROW_MODE=true

    F4 menambah: guard state machine penuh + auto-update pets.status → funded.
    """
    # Wallet: pending → confirmed segera
    if donation.payment_method == "wallet":
        donation.status = "confirmed"

    if settings.ESCROW_MODE:
        # confirmed → held (otomatis)
        donation.status = "held"
    else:
        # Tanpa escrow: recompute total segera
        db.flush()
        recompute_pet_raised(db, donation.pet_id)
        recompute_donor_total(db, donation.donor_id)
        auto_fund_check(db, donation.pet_id)

    donation.updated_at = datetime.now(timezone.utc).isoformat()
    db.flush()
    logger.info("on_donation_created: donation %s -> status=%s", donation.id, donation.status)
    return donation


def get_valid_transitions() -> dict[str, set[str]]:
    """Transisi status yang valid per architecture §5.1."""
    return {
        "pending": {"confirmed", "failed"},
        "confirmed": {"held", "refunded"},
        "held": {"released", "refunded"},
        "released": set(),  # terminal
        "refunded": set(),  # terminal
        "failed": set(),    # terminal
    }


def _validate_transition(current_status: str, target_status: str) -> None:
    """Raise 409 INVALID_STATE_TRANSITION bila transisi tidak diizinkan.

    Detail berupa string agar global HTTPException handler (main.py) menghasilkan
    error.code == "INVALID_STATE_TRANSITION".
    """
    valid = get_valid_transitions().get(current_status, set())
    if target_status not in valid:
        logger.warning("invalid transition %s -> %s", current_status, target_status)
        raise HTTPException(status_code=409, detail="INVALID_STATE_TRANSITION")


def auto_fund_check(db: Session, pet_id: int) -> None:
    """T-404: bila raised_amount >= target_amount DAN target_amount > 0
    DAN pet.status == 'available' → pet.status = 'funded' (architecture §5.2).

    Guard target_amount <= 0 (P8): hewan tanpa target tidak pernah auto-funded.
    """
    pet = db.query(Pet).filter(Pet.id == pet_id).first()
    if pet is None:
        return
    if pet.target_amount is None or pet.target_amount <= 0:
        return
    if pet.raised_amount >= pet.target_amount and pet.status == "available":
        pet.status = "funded"
        pet.updated_at = datetime.now(timezone.utc).isoformat()
        db.flush()
        logger.info(
            "pet %s auto-funded: raised=%s >= target=%s",
            pet_id,
            pet.raised_amount,
            pet.target_amount,
        )


def release_donation(db: Session, donation_id: int) -> Donation:
    """E-12: held → released. Recompute total + auto-funded check. Caller commit.

    Sesuai §5.3: release hanya valid dari status 'held'.
    """
    donation = db.query(Donation).filter(Donation.id == donation_id).first()
    if donation is None:
        raise HTTPException(status_code=404, detail="DONATION_NOT_FOUND")

    _validate_transition(donation.status, "released")

    donation.status = "released"
    donation.updated_at = datetime.now(timezone.utc).isoformat()
    db.flush()

    recompute_pet_raised(db, donation.pet_id)
    recompute_donor_total(db, donation.donor_id)
    auto_fund_check(db, donation.pet_id)

    db.commit()
    db.refresh(donation)
    logger.info("released donation %s (pet %s)", donation_id, donation.pet_id)
    return donation


def refund_donation(db: Session, donation_id: int) -> Donation:
    """E-13: held/confirmed → refunded. Recompute total (refunded bukan final). Caller commit."""
    donation = db.query(Donation).filter(Donation.id == donation_id).first()
    if donation is None:
        raise HTTPException(status_code=404, detail="DONATION_NOT_FOUND")

    _validate_transition(donation.status, "refunded")

    donation.status = "refunded"
    donation.updated_at = datetime.now(timezone.utc).isoformat()
    db.flush()

    # refunded TIDAK termasuk final statuses → raised_amount/total_donated turun
    recompute_pet_raised(db, donation.pet_id)
    recompute_donor_total(db, donation.donor_id)

    db.commit()
    db.refresh(donation)
    logger.info("refunded donation %s (pet %s)", donation_id, donation.pet_id)
    return donation
