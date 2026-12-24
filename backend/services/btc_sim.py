"""BTC simulation service — dummy addresses, no real Bitcoin.

Semua fungsi digate di belakang settings.ENABLE_SIMULATION (architecture §6, §7).
Tidak ada panggilan blockchain/external.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import Donation, Donor, Pet
from backend.services.fx import convert_to_myr

logger = logging.getLogger(__name__)


def _check_simulation_enabled() -> None:
    """Gate fitur BTC di belakang ENABLE_SIMULATION flag."""
    if not settings.ENABLE_SIMULATION:
        raise HTTPException(status_code=403, detail="SIMULATION_DISABLED")


def generate_tx_hash() -> str:
    """Simulated BTC transaction hash: 'sim_' + 16 hex chars."""
    return "sim_" + uuid.uuid4().hex[:16]


def generate_btc_address() -> str:
    """Simulated BTC address: 'bc1q-sim-' + 12 hex chars."""
    return "bc1q-sim-" + uuid.uuid4().hex[:12]


def convert_rm_to_btc_sim(amount_rm: float) -> float:
    """Konversi RM → simulasi BTC memakai rate tetap dari config."""
    rate = settings.BTC_SIM_RATE_RM_PER_BTC
    if rate <= 0:
        raise HTTPException(status_code=500, detail="BTC_SIM_RATE_INVALID")
    return round(amount_rm / rate, 10)


def create_btc_deposit(
    db: Session, donor_id: int, pet_id: int, amount: float, currency: str = "MYR"
) -> dict:
    """E-14: buat BTC deposit simulasi (status=pending).

    Per architecture §6.1:
    1. konversi nominal donatur (``amount`` dalam ``currency``) → MYR memakai kurs
       yang berlaku saat donasi dibuat
    2. generate tx_hash, btc_address
    3. konversi amount_rm → amount_btc_sim
    4. INSERT donasi dengan payment_method='btc_sim', currency='BTC_SIM'
    5. Response: tx_hash, btc_address, amount_rm, amount_btc_sim, status=pending
    """
    _check_simulation_enabled()

    if db.query(Pet).filter(Pet.id == pet_id).first() is None:
        raise HTTPException(status_code=404, detail="PET_NOT_FOUND")
    if db.query(Donor).filter(Donor.id == donor_id).first() is None:
        raise HTTPException(status_code=404, detail="DONOR_NOT_FOUND")

    # Mata uang asing dikonversi dulu ke MYR; `amount`/`currency` di DB selalu basis MYR.
    fx = convert_to_myr(amount, currency)
    amount_rm = fx["amount_myr"]

    # btc_sim mengizinkan RM1–RM100 (spec §9.2 / architecture §6)
    if not (1.0 <= amount_rm <= 100.0):
        raise HTTPException(status_code=422, detail="AMOUNT_OUT_OF_RANGE")

    tx_hash = generate_tx_hash()
    btc_address = generate_btc_address()
    amount_btc_sim = convert_rm_to_btc_sim(amount_rm)

    donation = Donation(
        pet_id=pet_id,
        donor_id=donor_id,
        amount=amount_rm,
        currency="BTC_SIM",
        payment_method="btc_sim",
        btc_address=btc_address,
        tx_hash=tx_hash,
        status="pending",
        is_simulated=1,
        created_at=datetime.now(timezone.utc).isoformat(),
        original_currency=fx["original_currency"],
        original_amount=fx["original_amount"],
        fx_rate=fx["fx_rate"],
    )
    db.add(donation)
    db.commit()
    db.refresh(donation)

    logger.info(
        "BTC deposit created: tx=%s donor=%s pet=%s", tx_hash, donor_id, pet_id
    )

    return {
        "id": donation.id,
        "tx_hash": tx_hash,
        "btc_address": btc_address,
        "amount_rm": amount_rm,
        "amount_btc_sim": amount_btc_sim,
        "original_currency": fx["original_currency"],
        "original_amount": fx["original_amount"],
        "fx_rate": fx["fx_rate"],
        "status": "pending",
        "is_simulated": True,
    }


def get_btc_status(db: Session, tx_hash: str) -> dict:
    """E-15: map donations.status → status sim BTC (architecture §6.1)."""
    _check_simulation_enabled()

    donation = db.query(Donation).filter(Donation.tx_hash == tx_hash).first()
    if donation is None:
        raise HTTPException(status_code=404, detail="TX_NOT_FOUND")

    status_map = {
        "pending": "pending",
        "confirmed": "confirmed",
        "held": "confirmed",
        "released": "confirmed",
        "refunded": "failed",
        "failed": "failed",
    }
    btc_status = status_map.get(donation.status, "pending")
    confirmations = 0 if btc_status == "pending" else 3

    return {
        "tx_hash": tx_hash,
        "status": btc_status,
        "confirmations_sim": confirmations,
        "donation_id": donation.id,
        "donation_status": donation.status,
    }


def confirm_btc_deposit(db: Session, tx_hash: str) -> dict:
    """E-16 (dev-only): pending → confirmed.

    Mensimulasikan event "Bitcoin network mengonfirmasi tx".
    Memakai ulang on_donation_created untuk transisi confirmed → held + recompute.
    """
    _check_simulation_enabled()

    donation = db.query(Donation).filter(Donation.tx_hash == tx_hash).first()
    if donation is None:
        raise HTTPException(status_code=404, detail="TX_NOT_FOUND")

    if donation.status != "pending":
        raise HTTPException(status_code=409, detail="INVALID_STATE_TRANSITION")

    # Per §5.1: pending → confirmed, lalu confirmed → held bila escrow.
    from backend.services.ledger import on_donation_created

    donation.status = "confirmed"
    db.flush()
    on_donation_created(db, donation)
    db.commit()
    db.refresh(donation)

    logger.info(
        "BTC deposit confirmed: tx=%s donation_status=%s", tx_hash, donation.status
    )

    return {
        "tx_hash": tx_hash,
        "status": donation.status,
        "updated_at": donation.updated_at,
    }
