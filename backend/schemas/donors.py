"""Skema Donor: DonorCreate (E-06) dan DonorResponse (E-06, E-07)."""

from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class DonorCreate(BaseModel):
    name: str
    email: str
    preferred_species: Optional[Literal["dog", "cat", "other", "any"]] = None
    preferred_cause: Optional[Literal["medical", "emergency", "general"]] = None

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        if not _EMAIL_RE.match(v):
            raise ValueError("Format email tidak valid.")
        return v


class DonorResponse(BaseModel):
    id: int
    name: str
    email: str
    preferred_species: Optional[str] = None
    preferred_cause: Optional[str] = None
    total_donated: float = 0
    created_at: str
    donation_count: Optional[int] = None
