"""F3-4 tests — Donations E-09..E-11 + minimal ledger."""

import io
import uuid

from backend.db.models import Pet
from backend.db.session import SessionLocal
from backend.main import app  # noqa: F401

_RUN = uuid.uuid4().hex[:8]


def _email(prefix: str) -> str:
    return f"{prefix}_{_RUN}@example.com"


def _sample_jpg_bytes():
    with open("data/uploads/milo_1.jpg", "rb") as f:
        return f.read()


def _create_pet(client, name="DonationPet", target_amount=100.0):
    files = {"photo": ("t.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
    r = client.post(
        "/api/pets",
        data={
            "name": name,
            "species": "cat",
            "story": "A friendly cat needing urgent help. Please donate!",
            "shelter_name": "TestShelter",
            "target_amount": target_amount,
        },
        files=files,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _create_donor(client, name="Donor"):
    r = client.post(
        "/api/donors",
        json={"name": name, "email": _email(name), "preferred_species": "cat"},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


# --- E-09 tests ---


def test_e09_create_donation_wallet(client):
    """POST /api/donations wallet → 201, status per ESCROW_MODE."""
    pet_id = _create_pet(client, name="E09Pet")
    donor_id = _create_donor(client, name="E09Donor")

    r = client.post(
        "/api/donations",
        json={
            "pet_id": pet_id,
            "donor_id": donor_id,
            "amount": 5.0,
            "payment_method": "wallet",
            "note": "semoga sembuh",
        },
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["id"] > 0
    assert data["amount"] == 5.0
    assert data["currency"] == "MYR"
    assert data["payment_method"] == "wallet"
    assert data["status"] in ("held", "confirmed"), f"got {data['status']}"
    assert data["escrow_mode"] in (True, False)
    assert data["is_simulated"] == 1
    assert data["note"] == "semoga sembuh"


def test_e09_pet_not_found(client):
    donor_id = _create_donor(client, name="E09PetNF")
    r = client.post(
        "/api/donations",
        json={"pet_id": 999999, "donor_id": donor_id, "amount": 5.0, "payment_method": "wallet"},
    )
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "PET_NOT_FOUND"


def test_e09_donor_not_found(client):
    pet_id = _create_pet(client, name="E09DonorNF")
    r = client.post(
        "/api/donations",
        json={"pet_id": pet_id, "donor_id": 999999, "amount": 5.0, "payment_method": "wallet"},
    )
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "DONOR_NOT_FOUND"


def test_e09_amount_out_of_range(client):
    pet_id = _create_pet(client, name="E09AmountOOR")
    donor_id = _create_donor(client, name="E09DonorOOR")

    r1 = client.post(
        "/api/donations",
        json={"pet_id": pet_id, "donor_id": donor_id, "amount": 10.0, "payment_method": "wallet"},
    )
    assert r1.status_code == 422

    r2 = client.post(
        "/api/donations",
        json={"pet_id": pet_id, "donor_id": donor_id, "amount": 0.50, "payment_method": "wallet"},
    )
    assert r2.status_code == 422


def test_e09_btc_sim_rejected(client):
    """btc_sim di E-09 → 400 (gunakan E-14 di F6)."""
    pet_id = _create_pet(client, name="E09BTC")
    donor_id = _create_donor(client, name="E09BTCDonor")
    r = client.post(
        "/api/donations",
        json={"pet_id": pet_id, "donor_id": donor_id, "amount": 5.0, "payment_method": "btc_sim"},
    )
    assert r.status_code in (400, 422)
    assert r.json()["error"]["code"] == "BTC_DONATIONS_USE_E14"


def test_e09_pet_already_funded(client):
    """Pet status='funded' → 409 PET_ALREADY_FUNDED."""
    pet_id = _create_pet(client, name="E09Funded")
    donor_id = _create_donor(client, name="E09FundedDonor")

    db = SessionLocal()
    pet = db.query(Pet).filter(Pet.id == pet_id).first()
    pet.status = "funded"
    db.commit()
    db.close()

    r = client.post(
        "/api/donations",
        json={"pet_id": pet_id, "donor_id": donor_id, "amount": 5.0, "payment_method": "wallet"},
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "PET_ALREADY_FUNDED"


# --- E-10 tests ---


def test_e10_list_donations(client):
    r = client.get("/api/donations")
    assert r.status_code == 200
    data = r.json()
    assert "total" in data and "items" in data


def test_e10_filter_by_pet(client):
    pet_id = _create_pet(client, name="E10Pet")
    donor_id = _create_donor(client, name="E10Donor")
    client.post(
        "/api/donations",
        json={"pet_id": pet_id, "donor_id": donor_id, "amount": 3.0, "payment_method": "wallet"},
    )

    r = client.get("/api/donations", params={"pet_id": pet_id})
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) >= 1
    for item in items:
        assert item["pet_id"] == pet_id


def test_e10_filter_by_donor(client):
    donor_id = _create_donor(client, name="E10FilterDonor")
    r = client.get("/api/donations", params={"donor_id": donor_id})
    assert r.status_code == 200
    for item in r.json()["items"]:
        assert item["donor_id"] == donor_id


# --- E-11 tests ---


def test_e11_get_donation_detail(client):
    pet_id = _create_pet(client, name="E11Pet")
    donor_id = _create_donor(client, name="E11Donor")
    r1 = client.post(
        "/api/donations",
        json={"pet_id": pet_id, "donor_id": donor_id, "amount": 4.0, "payment_method": "wallet"},
    )
    did = r1.json()["id"]

    r2 = client.get(f"/api/donations/{did}")
    assert r2.status_code == 200
    assert r2.json()["id"] == did


def test_e11_not_found(client):
    r = client.get("/api/donations/999999")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "DONATION_NOT_FOUND"


# --- Ledger verification ---


def test_ledger_on_donation_created_default_escrow(client):
    """ESCROW_MODE=true (default): donation → held, raised_amount tetap 0."""
    pet_id = _create_pet(client, name="LedgerTest")
    donor_id = _create_donor(client, name="LedgerDonor")

    r1 = client.post(
        "/api/donations",
        json={"pet_id": pet_id, "donor_id": donor_id, "amount": 5.0, "payment_method": "wallet"},
    )
    assert r1.status_code == 201
    assert r1.json()["status"] == "held"

    r_pet = client.get(f"/api/pets/{pet_id}")
    assert r_pet.json()["raised_amount"] == 0.0


def test_ledger_donor_total_unchanged_default_escrow(client):
    """ESCROW_MODE=true: donatur bayar tapi total_donated tetap 0 (belum released)."""
    pet_id = _create_pet(client, name="LedgerDonorTotal")
    donor_id = _create_donor(client, name="LedgerDonorTotalD")

    client.post(
        "/api/donations",
        json={"pet_id": pet_id, "donor_id": donor_id, "amount": 5.0, "payment_method": "wallet"},
    )

    r_donor = client.get(f"/api/donors/{donor_id}")
    assert r_donor.json()["total_donated"] == 0.0
    assert r_donor.json()["donation_count"] == 1
