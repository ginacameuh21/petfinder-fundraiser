"""BTC simulation endpoints — E-14, E-15, E-16 (pure dummy, no real Bitcoin)."""

import logging

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.main import limiter
from backend.services.btc_sim import (
    confirm_btc_deposit,
    create_btc_deposit,
    get_btc_status,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/btc", tags=["btc-simulation"])


class BTCDepositRequest(BaseModel):
    donor_id: int = Field(..., gt=0)
    pet_id: int = Field(..., gt=0)
    # `amount_rm` = nominal yang diisi donatur. Bila `currency` bukan "MYR", nilainya
    # dinyatakan dalam mata uang tersebut dan dikonversi ke MYR di service.
    amount_rm: float = Field(..., gt=0)
    currency: str = "MYR"


@router.post("/deposit", status_code=201)
@limiter.limit("10/minute")
def btc_deposit(
    request: Request, body: BTCDepositRequest, db: Session = Depends(get_db)
) -> dict:
    """E-14: buat BTC deposit simulasi."""
    return create_btc_deposit(
        db=db,
        donor_id=body.donor_id,
        pet_id=body.pet_id,
        amount=body.amount_rm,
        currency=body.currency,
    )


@router.get("/status/{tx_hash}")
def btc_status(tx_hash: str, db: Session = Depends(get_db)) -> dict:
    """E-15: cek status BTC deposit."""
    return get_btc_status(db=db, tx_hash=tx_hash)


@router.post("/confirm/{tx_hash}")
def btc_confirm(tx_hash: str, db: Session = Depends(get_db)) -> dict:
    """E-16: simulasikan konfirmasi BTC (dev-only)."""
    return confirm_btc_deposit(db=db, tx_hash=tx_hash)
