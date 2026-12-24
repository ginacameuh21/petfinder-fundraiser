"""Community engagement endpoints — aksi terverifikasi → dana sponsor."""

import logging

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.main import limiter
from backend.schemas.engagement import (
    EngagementActionRequest,
    EngagementActionResult,
    EngagementSummary,
)
from backend.services.engagement import (
    client_key_for,
    engagement_summary,
    record_action,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/engagement", tags=["engagement"])


def _client_ip(request: Request) -> str | None:
    """IP klien; hormati X-Forwarded-For bila di belakang proxy."""
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None


@router.post("/actions", response_model=EngagementActionResult)
@limiter.limit("30/minute")
def create_action(
    request: Request,
    payload: EngagementActionRequest,
    db: Session = Depends(get_db),
) -> EngagementActionResult:
    """Rekam aksi komunitas terverifikasi (share/profil/donasi berulang).

    Selalu 200; hasilnya `credited` atau `rejected` + `reason` (agar abuse audit
    tetap transparan tanpa memutus alur UI)."""
    result = record_action(
        db,
        donor_id=payload.donor_id,
        action_type=payload.action_type,
        pet_id=payload.pet_id,
        client_key=client_key_for(_client_ip(request)),
    )
    return EngagementActionResult(**result)


@router.get("/summary", response_model=EngagementSummary)
def get_summary(
    donor_id: int = Query(..., ge=1), db: Session = Depends(get_db)
) -> EngagementSummary:
    """Ringkasan engagement donatur + sisa pool dana sponsor."""
    return EngagementSummary(**engagement_summary(db, donor_id))
