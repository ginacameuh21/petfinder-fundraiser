"""Skema Donation: DonationCreate (E-09) dan DonationResponse (E-09..E-11)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, field_validator


class DonationCreate(BaseModel):
    pet_id: int
    donor_id: int
    payment_method: Literal["wallet", "btc_sim"] = "wallet"
    amount: float
    currency: str = "MYR"  # mata uang yang diisi donatur; dikonversi ke MYR di server
    note: Optional[str] = None

    @field_validator("amount")
    @classmethod
    def _validate_amount(cls, v: float, info) -> float:
        """Nominal harus > 0. Rentang RM (wallet: RM1–RM5) dicek SETELAH konversi
        ke MYR di router, karena `amount` di sini masih dalam mata uang donatur."""
        if v <= 0:
            raise ValueError("amount must be > 0.")
        return v


class DonationResponse(BaseModel):
    id: int
    pet_id: int
    donor_id: int
    amount: float  # selalu basis MYR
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
    # Donasi multi-mata-uang: nominal asli + kurs saat donasi dibuat (NULL bila MYR).
    original_currency: Optional[str] = None
    original_amount: Optional[float] = None
    fx_rate: Optional[float] = None


class DonationListResponse(BaseModel):
    total: int
    items: list[DonationResponse]
