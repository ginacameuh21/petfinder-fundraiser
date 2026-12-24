"""Skema Pydantic untuk community engagement → funding."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

ActionType = Literal["share_pet", "complete_profile", "recurring_donation"]


class EngagementActionRequest(BaseModel):
    donor_id: int = Field(..., ge=1)
    action_type: ActionType
    pet_id: Optional[int] = Field(None, ge=1)


class EngagementActionResult(BaseModel):
    status: Literal["credited", "rejected"]
    action_type: str
    reason: Optional[str] = None
    pet_id: Optional[int] = None
    contribution_myr: float = 0.0
    points: int = 0
    sponsor_pool_remaining: Optional[float] = None


class EngagementSummary(BaseModel):
    donor_id: int
    verified_actions: int
    blocked_actions: int
    sponsor_funds_unlocked_myr: float
    points: int
    sponsor_pool_remaining_myr: float
