"""F3-1 verification — schemas + scoring service + file handler."""

from pathlib import Path

import pytest

from backend.schemas.pets import PetResponse
from backend.services.file_handler import validate_image_magic
from backend.services.scoring import ScoringService


def test_scoring_service_loads():
    """ScoringService loads all 4 models without error."""
    svc = ScoringService.load(Path("models"))
    assert svc.vision_model is not None
    assert svc.text_model is not None


def test_score_pet_returns_valid():
    """Score on real dummy image returns valid range."""
    svc = ScoringService.load(Path("models"))
    result = svc.score_pet(
        image_path="data/uploads/milo_1.jpg",
        story="Milo is a friendly healthy cat looking for a loving home. " * 3,
        age_months=12,
        medical_condition="healthy",
        days_in_shelter=5,
    )
    assert 0 <= result["urgency_score"] <= 100
    assert 0 <= result["emotional_appeal"] <= 100
    assert 0 <= result["confidence"] <= 1
    assert result["urgency_label"] in ["Low", "Medium", "High", "Critical"]


def test_pet_response_schema():
    """PetResponse validates against all required fields."""
    data = {
        "id": 1,
        "name": "Test",
        "species": "cat",
        "story": "test " * 5,
        "photo_url": "/static/uploads/test.jpg",
        "shelter_name": "TestShelter",
        "created_at": "2026-12-18T00:00:00Z",
    }
    resp = PetResponse(**data)
    assert resp.is_indicative is False  # default


def test_validate_image_magic_valid():
    """JPEG magic bytes pass."""
    jpg_header = b"\xff\xd8\xff\xe0" + b"\x00" * 100
    ext = validate_image_magic(jpg_header)
    assert ext == "jpg"


def test_validate_image_magic_invalid():
    """Random bytes fail."""
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        validate_image_magic(b"not an image")
    assert exc.value.status_code == 400
