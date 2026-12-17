"""Skema Score: ScoreResponse (E-05)."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class ScoreResponse(BaseModel):
    pet_id: int
    urgency_score: float
    emotional_appeal: float
    confidence: float
    urgency_label: str
    is_indicative: bool
    score_version: Optional[str] = None
