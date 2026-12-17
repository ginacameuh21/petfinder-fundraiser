"""Helper: derive urgency_label dan is_indicative dari skor mentah."""

from __future__ import annotations

from typing import Optional


def urgency_label_from_score(score: Optional[float]) -> Optional[str]:
    if score is None:
        return None
    if score >= 75:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 25:
        return "Medium"
    return "Low"


def is_indicative_from_confidence(confidence: Optional[float]) -> bool:
    """True bila confidence < 0.60 (per spec §5.3)."""
    if confidence is None:
        return True
    return confidence < 0.60
