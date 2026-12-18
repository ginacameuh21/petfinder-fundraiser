"""Recommendations endpoint — personalized pet matches (E-08)."""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db.models import Donor
from backend.db.session import get_db
from backend.services.recommend import get_recommendations

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


class RecommendationItem(BaseModel):
    pet_id: int
    name: str
    match_score: float
    urgency_score: Optional[float] = None
    emotional_appeal: Optional[float] = None
    reason: str


class RecommendationResponse(BaseModel):
    donor_id: int
    items: list[RecommendationItem]


@router.get("", response_model=RecommendationResponse)
def recommend(
    donor_id: int = Query(..., description="ID donatur (wajib)"),
    top_k: int = Query(10, ge=1, le=50),
    species: Optional[str] = Query(None),
    min_urgency: Optional[float] = Query(None),
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    """E-08: rekomendasi hewan untuk donatur, diurutkan berdasarkan match_score desc."""
    donor = db.query(Donor).filter(Donor.id == donor_id).first()
    if donor is None:
        raise HTTPException(status_code=404, detail="DONOR_NOT_FOUND")

    items = get_recommendations(
        db, donor, top_k=top_k, species_filter=species, min_urgency=min_urgency
    )
    return RecommendationResponse(donor_id=donor_id, items=items)
