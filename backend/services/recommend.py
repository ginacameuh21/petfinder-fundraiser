"""RecommendationService — match donor preferences to pets (spec §5.4)."""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from backend.db.models import Donor, Pet

logger = logging.getLogger(__name__)

# Bobot penuh per spec §5.4
W_SPECIES = 0.35
W_CAUSE = 0.25
W_URGENCY = 0.25
W_APPEAL = 0.15

# Pemetaan kondisi medis → kategori penyebab
CAUSE_MAP = {"critical": "emergency", "injured": "medical", "healthy": "general"}


def _cause_match(pet: Pet, preferred_cause: str) -> float:
    pet_cause = CAUSE_MAP.get(pet.medical_condition, "general")
    return 1.0 if pet_cause == preferred_cause else 0.0


def compute_match_score(pet: Pet, donor: Donor) -> float:
    """match_score ∈ [0,1] per spec §5.4.

    Bobot preferensi yang tidak diisi (species kosong/'any', cause kosong)
    diabaikan, lalu bobot aktif dinormalisasi agar totalnya 1
    (Interpretasi A: skor tetap 0–1 agar konsisten untuk UI).
    """
    urgency = (pet.urgency_score or 0) / 100.0
    appeal = (pet.emotional_appeal or 0) / 100.0

    has_species_pref = bool(donor.preferred_species) and donor.preferred_species != "any"
    has_cause_pref = donor.preferred_cause is not None

    terms: list[tuple[float, float]] = [(W_URGENCY, urgency), (W_APPEAL, appeal)]
    if has_species_pref:
        species_match = 1.0 if pet.species == donor.preferred_species else 0.0
        terms.append((W_SPECIES, species_match))
    if has_cause_pref:
        terms.append((W_CAUSE, _cause_match(pet, donor.preferred_cause)))

    total_weight = sum(w for w, _ in terms)
    if total_weight == 0:
        return 0.0
    return sum(w * v for w, v in terms) / total_weight


def _build_reason(pet: Pet, donor: Donor) -> str:
    """Alasan human-readable untuk UI."""
    parts: list[str] = []
    if bool(donor.preferred_species) and donor.preferred_species != "any":
        if pet.species == donor.preferred_species:
            parts.append(f"{pet.species} species matches")
        else:
            parts.append(f"different species ({pet.species})")

    if donor.preferred_cause:
        pet_cause = CAUSE_MAP.get(pet.medical_condition, "general")
        if pet_cause == donor.preferred_cause:
            parts.append(f"{pet_cause} case")

    if pet.urgency_score is not None and pet.urgency_score >= 75:
        parts.append("urgent")

    if not parts:
        return "Recommended based on urgency"
    return "Match: " + " + ".join(parts)


def get_recommendations(
    db: Session,
    donor: Donor,
    top_k: int = 10,
    species_filter: Optional[str] = None,
    min_urgency: Optional[float] = None,
) -> list[dict]:
    """Ambil top_k hewan `available` terbaik untuk donor."""
    query = db.query(Pet).filter(Pet.status == "available")
    if species_filter:
        query = query.filter(Pet.species == species_filter)
    if min_urgency is not None:
        query = query.filter(Pet.urgency_score >= min_urgency)

    pets = query.all()

    scored = [
        {
            "pet_id": pet.id,
            "name": pet.name,
            "match_score": round(compute_match_score(pet, donor), 4),
            "urgency_score": pet.urgency_score,
            "emotional_appeal": pet.emotional_appeal,
            "reason": _build_reason(pet, donor),
        }
        for pet in pets
    ]

    scored.sort(key=lambda x: x["match_score"], reverse=True)
    return scored[:top_k]
