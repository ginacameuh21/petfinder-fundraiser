"""F3-3 tests — Donors (E-06, E-07) + Recommendations (E-08)."""

import io
import uuid

from backend.main import app  # noqa: F401

# Suffix unik per run agar test idempotent (DB SQLite nyata, email UNIQUE).
_RUN = uuid.uuid4().hex[:8]


def _email(prefix: str) -> str:
    return f"{prefix}-{_RUN}@example.com"


def _sample_jpg_bytes():
    with open("data/uploads/milo_1.jpg", "rb") as f:
        return f.read()


VALID_PET = {
    "name": "TestPetF33",
    "species": "cat",
    "story": "A friendly cat looking for a loving home. Needs attention.",
    "shelter_name": "TestShelter",
}


# --- E-06 tests ---


def test_e06_create_donor(client):
    """POST /api/donors creates new donor."""
    email = _email("testdonor")
    r = client.post(
        "/api/donors",
        json={
            "name": "TestDonor",
            "email": email,
            "preferred_species": "cat",
            "preferred_cause": "medical",
        },
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["id"] > 0
    assert data["email"] == email
    assert data["total_donated"] == 0
    assert data["created_at"]


def test_e06_duplicate_email(client):
    """Duplicate email → 409."""
    email = _email("dup")
    r1 = client.post("/api/donors", json={"name": "DupTest", "email": email})
    assert r1.status_code == 201
    r2 = client.post("/api/donors", json={"name": "DupTest2", "email": email})
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"


def test_e06_invalid_email(client):
    """Invalid email format → 422."""
    r = client.post("/api/donors", json={"name": "BadEmail", "email": "not-an-email"})
    assert r.status_code == 422


def test_e06_invalid_preferences(client):
    """Invalid species/cause → 422."""
    r1 = client.post(
        "/api/donors",
        json={"name": "BadSpecies", "email": _email("bs"), "preferred_species": "elephant"},
    )
    assert r1.status_code == 422

    r2 = client.post(
        "/api/donors",
        json={"name": "BadCause", "email": _email("bc"), "preferred_cause": "unknown_cause"},
    )
    assert r2.status_code == 422


# --- E-07 tests ---


def test_e07_get_donor(client):
    """GET /api/donors/{id} returns donor."""
    r1 = client.post(
        "/api/donors",
        json={"name": "DetailDonor", "email": _email("detail"), "preferred_species": "dog"},
    )
    donor_id = r1.json()["id"]

    r2 = client.get(f"/api/donors/{donor_id}")
    assert r2.status_code == 200
    assert r2.json()["name"] == "DetailDonor"
    assert r2.json()["preferred_species"] == "dog"
    assert r2.json()["donation_count"] == 0


def test_e07_not_found(client):
    """GET /api/donors/999999 → 404."""
    r = client.get("/api/donors/999999")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "DONOR_NOT_FOUND"


# --- E-08 tests ---


def test_e08_recommendations(client):
    """GET /api/recommendations returns items sorted by match_score desc."""
    r1 = client.post(
        "/api/donors",
        json={
            "name": "RecDonor",
            "email": _email("rec"),
            "preferred_species": "cat",
            "preferred_cause": "medical",
        },
    )
    donor_id = r1.json()["id"]

    r_pets = client.get("/api/pets")
    if r_pets.json()["total"] == 0:
        files = {"photo": ("t.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
        client.post("/api/pets", data=VALID_PET, files=files)

    r2 = client.get("/api/recommendations", params={"donor_id": donor_id})
    assert r2.status_code == 200
    data = r2.json()
    assert data["donor_id"] == donor_id
    assert "items" in data
    scores = [item["match_score"] for item in data["items"]]
    assert scores == sorted(scores, reverse=True), "match_score harus urut menurun"
    if data["items"]:
        assert 0.0 <= scores[0] <= 1.0
        assert data["items"][0]["reason"]


def test_e08_donor_not_found(client):
    """Invalid donor_id → 404."""
    r = client.get("/api/recommendations", params={"donor_id": 999999})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "DONOR_NOT_FOUND"


def test_e08_missing_donor_id(client):
    """Missing donor_id → 422."""
    r = client.get("/api/recommendations")
    assert r.status_code == 422


def test_e08_top_k_limit(client):
    """top_k param limits results."""
    r1 = client.post("/api/donors", json={"name": "TopKDonor", "email": _email("topk")})
    donor_id = r1.json()["id"]

    r2 = client.get("/api/recommendations", params={"donor_id": donor_id, "top_k": 2})
    assert r2.status_code == 200
    assert len(r2.json()["items"]) <= 2


def test_e08_species_filter(client):
    """species filter restricts recommended pets."""
    r1 = client.post("/api/donors", json={"name": "SpeciesFilter", "email": _email("sf")})
    donor_id = r1.json()["id"]
    r2 = client.get("/api/recommendations", params={"donor_id": donor_id, "species": "cat"})
    assert r2.status_code == 200
    # semua item harus cat
    for item in r2.json()["items"]:
        detail = client.get(f"/api/pets/{item['pet_id']}").json()
        assert detail["species"] == "cat"


# --- match_score formula verification ---


def test_match_score_formula_deterministic(client):
    """Same donor + pet → same match_score across calls."""
    r1 = client.post(
        "/api/donors",
        json={
            "name": "FormulaTest",
            "email": _email("formula"),
            "preferred_species": "cat",
            "preferred_cause": "medical",
        },
    )
    donor_id = r1.json()["id"]

    rec1 = client.get("/api/recommendations", params={"donor_id": donor_id}).json()
    rec2 = client.get("/api/recommendations", params={"donor_id": donor_id}).json()

    assert len(rec1["items"]) == len(rec2["items"])
    if rec1["items"]:
        assert rec1["items"][0]["match_score"] == rec2["items"][0]["match_score"]


def test_match_score_no_preference_range(client):
    """Donor tanpa preferensi → match_score tetap di [0,1] (Interpretasi A)."""
    r1 = client.post("/api/donors", json={"name": "NoPref", "email": _email("nopref")})
    donor_id = r1.json()["id"]
    r2 = client.get("/api/recommendations", params={"donor_id": donor_id})
    assert r2.status_code == 200
    for item in r2.json()["items"]:
        assert 0.0 <= item["match_score"] <= 1.0
