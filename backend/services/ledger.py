"""LedgerService — minimal untuk F3-4. F4 akan menambah state machine penuh.

Semua recompute dihitung ulang dari ledger (SUM), bukan increment manual,
sehingga idempoten (architecture §5.2/P4).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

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

    donation.updated_at = datetime.now(timezone.utc).isoformat()
    db.flush()
    logger.info("on_donation_created: donation %s -> status=%s", donation.id, donation.status)
    return donation
