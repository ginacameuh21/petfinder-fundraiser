"""Skema Pydantic untuk AI Profile/Poster Writer (fitur premium mikro)."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class WriterSignals(BaseModel):
    """Sinyal ML yang dipakai ulang untuk memilih hook & nada copy."""

    urgency_label: Optional[str] = None
    urgency_score: Optional[float] = None
    emotional_appeal: Optional[float] = None
    confidence: Optional[float] = None


class WriterPreview(BaseModel):
    """Hasil GRATIS — headline + cuplikan; sisa terkunci."""

    headline: str
    teaser: str
    hashtags: list[str]
    signals: WriterSignals
    tone: str = "warm"
    price_myr: float
    locked: bool = True


class WriterResult(BaseModel):
    """Hasil PREMIUM (setelah unlock) — copy penuh + poster."""

    headline: str
    description: str
    social_post: str
    hashtags: list[str]
    signals: WriterSignals
    poster_url: Optional[str] = None
    receipt_id: int
    amount_myr: float
    already_unlocked: bool = False
    price_myr: float
