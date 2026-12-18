"""Skema Donation: DonationCreate (E-09) dan DonationResponse (E-09..E-11)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, field_validator


class DonationCreate(BaseModel):
    pet_id: int
    donor_id: int
    payment_method: Literal["wallet", "btc_sim"] = "wallet"
    amount: float
    note: Optional[str] = None

    @field_validator("amount")
    @classmethod
    def _validate_amount(cls, v: float, info) -> float:
        """Wallet: amount ∈ [1.0, 5.0] (architecture §3, E-09)."""
        if v <= 0:
            raise ValueError("amount harus > 0.")
        if info.data.get("payment_method", "wallet") == "wallet" and not (
            1.0 <= v <= 5.0
        ):
            raise ValueError("AMOUNT_OUT_OF_RANGE: nominal wallet harus antara RM1 dan RM5.")
        return v


class DonationResponse(BaseModel):
    id: int
    pet_id: int
    donor_id: int
    amount: float
    currency: str
    payment_method: str
    status: str
    is_simulated: bool = True
    escrow_mode: Optional[bool] = None  # nilai settings.ESCROW_MODE saat response dibuat
    note: Optional[str] = None
    created_at: str
    updated_at: Optional[str] = None
    tx_hash: Optional[str] = None
    btc_address: Optional[str] = None


class DonationListResponse(BaseModel):
    total: int
    items: list[DonationResponse]
