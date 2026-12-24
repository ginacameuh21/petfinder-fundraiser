"""Skema Donor: registrasi, login, reset password, dan respons profil."""

from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(v: str) -> str:
    if not _EMAIL_RE.match(v):
        raise ValueError("Invalid email format.")
    return v


def _validate_password(v: str) -> str:
    if len(v) < 6:
        raise ValueError("Password must be at least 6 characters.")
    return v


class DonorCreate(BaseModel):
    name: str
    email: str
    # Optional agar kompatibel dengan seed/test lama; UI registrasi mewajibkannya.
    password: Optional[str] = None
    preferred_species: Optional[Literal["dog", "cat", "other", "any"]] = None
    preferred_cause: Optional[Literal["medical", "emergency", "general"]] = None

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("password")
    @classmethod
    def _password(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None else _validate_password(v)


class DonorLogin(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _validate_email(v)


class DonorPasswordReset(BaseModel):
    email: str
    new_password: str

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("new_password")
    @classmethod
    def _new_password(cls, v: str) -> str:
        return _validate_password(v)


class DonorResponse(BaseModel):
    id: int
    name: str
    email: str
    preferred_species: Optional[str] = None
    preferred_cause: Optional[str] = None
    total_donated: float = 0
    created_at: str
    donation_count: Optional[int] = None
    # Gamifikasi (diturunkan dari donasi terhitung + aksi komunitas terverifikasi):
    points: int = 0
    engagement_points: int = 0
    stars: int = 0
    level_label: Optional[str] = None
    counted_donations: Optional[int] = None
    next_star_points: Optional[int] = None
    next_level_label: Optional[str] = None
    star_progress: float = 0.0


class DonorLeaderboardEntry(BaseModel):
    donor_id: int
    name: str
    points: int
    engagement_points: int = 0
    stars: int
    level_label: str
    counted_donations: int
    counted_total_myr: float


class DonorLeaderboardResponse(BaseModel):
    items: list[DonorLeaderboardEntry]
