"""Skema Pet: PetResponse (E-02, E-04) dan PetListResponse (E-03)."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class PetResponse(BaseModel):
    id: int
    name: str
    species: str  # dog|cat|other
    breed: Optional[str] = None
    age_months: Optional[int] = None
    gender: str = "unknown"
    location: Optional[str] = None
    story: str
    photo_url: str  # /static/uploads/{filename}
    shelter_name: str
    shelter_contact: Optional[str] = None
    medical_condition: str = "healthy"
    days_in_shelter: int = 0
    target_amount: float = 0
    raised_amount: float = 0
    urgency_score: Optional[float] = None
    emotional_appeal: Optional[float] = None
    confidence: Optional[float] = None
    urgency_label: Optional[str] = None  # derived
    is_indicative: bool = False  # derived: confidence < 0.60
    score_version: Optional[str] = None
    status: str = "available"
    created_at: str
    updated_at: Optional[str] = None
    warning: Optional[str] = None  # e.g. MODEL_UNAVAILABLE
    message: Optional[str] = None  # human-readable note


class PetListResponse(BaseModel):
    total: int
    items: list[PetResponse]
