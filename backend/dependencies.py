"""FastAPI dependency injection — ScoringService dari app.state."""

from __future__ import annotations

from fastapi import Request

from backend.services.scoring import ScoringService


def get_scoring_service(request: Request) -> ScoringService:
    service = getattr(request.app.state, "scoring_service", None)
    if service is None:
        raise RuntimeError("ScoringService not initialized — check lifespan")
    return service
