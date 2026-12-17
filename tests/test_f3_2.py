"""F3-2 tests — Pets endpoints E-02..E-05."""

import io

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(scope="session")
def client():
    """TestClient dengan lifespan aktif (memuat ScoringService sekali)."""
    with TestClient(app) as c:
        yield c


def _sample_jpg_bytes():
    with open("data/uploads/milo.jpg", "rb") as f:
        return f.read()


def _sample_png_bytes():
    # Pakai jpg untuk kedua kasus (magic-byte valid); cukup untuk kontrak.
    return _sample_jpg_bytes()


VALID_PET = {
    "name": "TestPet",
    "species": "cat",
    "story": "A friendly cat looking for a loving home. Needs attention and care.",
    "shelter_name": "TestShelter",
    "medical_condition": "healthy",
    "days_in_shelter": 10,
    "age_months": 24,
    "target_amount": 100.0,
}


# --- E-02 tests ---


def test_e02_upload_success(client):
    """POST /api/pets with valid data → 201 with scores."""
    files = {"photo": ("test.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
    r = client.post("/api/pets", data=VALID_PET, files=files)
    assert r.status_code == 201, f"Expected 201, got {r.status_code}: {r.text}"
    data = r.json()
    assert data["id"] > 0
    assert data["name"] == "TestPet"
    assert data["urgency_score"] is not None
    assert 0 <= data["urgency_score"] <= 100
    assert data["urgency_label"] in ["Low", "Medium", "High", "Critical"]
    assert data["photo_url"].startswith("/static/uploads/")


def test_e02_invalid_species(client):
    """species not in enum → 422."""
    files = {"photo": ("test.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
    data = {**VALID_PET, "species": "elephant"}
    r = client.post("/api/pets", data=data, files=files)
    assert r.status_code == 422


def test_e02_story_too_short(client):
    """story < 20 chars → 422."""
    files = {"photo": ("test.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
    data = {**VALID_PET, "story": "short"}
    r = client.post("/api/pets", data=data, files=files)
    assert r.status_code == 422


def test_e02_invalid_file_type(client):
    """Non-image upload → 415."""
    files = {"photo": ("test.txt", io.BytesIO(b"not an image"), "text/plain")}
    r = client.post("/api/pets", data=VALID_PET, files=files)
    assert r.status_code == 415


def test_e02_fake_jpg_rejected(client):
    """File with .jpg extension but fake magic bytes → 400."""
    files = {"photo": ("fake.jpg", io.BytesIO(b"this is not a jpg"), "image/jpeg")}
    r = client.post("/api/pets", data=VALID_PET, files=files)
    assert r.status_code == 400


def test_e02_model_unavailable_returns_201_with_warning(client):
    """E-02 saat model tak tersedia → tetap 201 + warning (architecture §E-02, K4)."""
    saved = getattr(app.state, "scoring_service", None)
    app.state.scoring_service = None
    try:
        files = {"photo": ("test.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
        r = client.post(
            "/api/pets", data={**VALID_PET, "name": "NoModelTest"}, files=files
        )
    finally:
        app.state.scoring_service = saved
    assert r.status_code == 201
    data = r.json()
    assert data["urgency_score"] is None
    assert data["emotional_appeal"] is None
    assert data["confidence"] is None
    assert data["is_indicative"] is True
    assert data["warning"] == "MODEL_UNAVAILABLE"
    assert "id" in data  # agar client dapat re-score via E-05


# --- E-03 tests ---


def test_e03_list_default(client):
    """GET /api/pets returns list (default status=available)."""
    r = client.get("/api/pets")
    assert r.status_code == 200
    data = r.json()
    assert "total" in data and "items" in data
    assert data["total"] >= 1  # dari test sebelumnya / seed


def test_e03_filter_species(client):
    """Filter by species."""
    r = client.get("/api/pets", params={"species": "cat"})
    assert r.status_code == 200
    data = r.json()
    for item in data["items"]:
        assert item["species"] == "cat"


def test_e03_pagination(client):
    """Limit + offset."""
    r = client.get("/api/pets", params={"limit": 2, "offset": 0})
    assert r.status_code == 200
    data = r.json()
    assert len(data["items"]) <= 2


def test_e03_sort_by_urgency(client):
    """Sort by urgency_score desc."""
    r = client.get(
        "/api/pets", params={"sort": "urgency_score", "order": "desc", "limit": 5}
    )
    assert r.status_code == 200
    items = r.json()["items"]
    if len(items) >= 2:
        scores = [item["urgency_score"] or 0 for item in items]
        assert scores == sorted(scores, reverse=True)


# --- E-04 tests ---


def test_e04_get_by_id(client):
    """GET /api/pets/{id} returns pet."""
    files = {"photo": ("test.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
    r1 = client.post("/api/pets", data={**VALID_PET, "name": "DetailTest"}, files=files)
    pet_id = r1.json()["id"]

    r2 = client.get(f"/api/pets/{pet_id}")
    assert r2.status_code == 200
    assert r2.json()["name"] == "DetailTest"
    assert r2.json()["photo_url"].startswith("/static/uploads/")


def test_e04_not_found(client):
    """GET /api/pets/999999 → 404."""
    r = client.get("/api/pets/999999")
    assert r.status_code == 404
    assert "error" in r.json()


# --- E-05 tests ---


def test_e05_rescore(client):
    """POST /api/pets/{id}/score updates scores."""
    files = {"photo": ("test.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
    r1 = client.post("/api/pets", data={**VALID_PET, "name": "RescoreTest"}, files=files)
    pet_id = r1.json()["id"]
    old_score = r1.json()["urgency_score"]

    r2 = client.post(
        f"/api/pets/{pet_id}/score",
        json={
            "story": "URGENT! This cat needs immediate surgery after an accident. "
            "Critical condition!"
        },
    )
    assert r2.status_code == 200
    data = r2.json()
    assert data["pet_id"] == pet_id
    assert data["urgency_score"] is not None
    assert data["urgency_score"] > old_score or data["urgency_score"] >= 75


def test_e05_not_found(client):
    """POST /api/pets/999999/score → 404."""
    r = client.post("/api/pets/999999/score", json={"story": "test " * 10})
    assert r.status_code == 404


# --- Error schema uniformity test ---


def test_error_schema_uniform(client):
    """All error responses follow {"error": {"code", "message", "details"}}."""
    r = client.get("/api/pets/999999")
    data = r.json()
    assert "error" in data
    assert "code" in data["error"]
    assert "message" in data["error"]
