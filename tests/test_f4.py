"""F4 tests — Escrow release/refund (E-12/E-13) + auto-funded (T-404).

Memakai fixture `client` (session-scoped) dari conftest — lifespan aktif → model termuat.
State non-default (pending/confirmed) disiapkan lewat manipulasi DB langsung.
"""

import io
import uuid

from backend.db.models import Donation
from backend.db.session import SessionLocal

_RUN = uuid.uuid4().hex[:8]


def _email(prefix: str) -> str:
    return f"{prefix}_{_RUN}@example.com"


def _sample_jpg_bytes():
    with open("data/uploads/milo_1.jpg", "rb") as f:
        return f.read()


def _create_pet(client, name, target_amount):
    files = {"photo": ("t.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
    r = client.post(
        "/api/pets",
        data={
            "name": name,
            "species": "cat",
            "story": "Test story for F4 escrow. " * 5,
            "shelter_name": "TestShelter",
            "target_amount": target_amount,
        },
        files=files,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _create_donor(client, name):
    r = client.post("/api/donors", json={"name": name, "email": _email(name)})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _create_held_donation(client, pet_id, donor_id, amount=5.0):
    r = client.post(
        "/api/donations",
        json={
            "pet_id": pet_id,
            "donor_id": donor_id,
            "amount": amount,
            "payment_method": "wallet",
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def _setup_pet_donation(client, suffix, target_amount=100.0, amount=5.0):
    """Buat pet + donor + 1 donation (held). Return context dict."""
    pet_id = _create_pet(client, f"F4Pet_{suffix}", target_amount)
    donor_id = _create_donor(client, f"F4Donor_{suffix}")
    donation = _create_held_donation(client, pet_id, donor_id, amount)
    return {
        "pet_id": pet_id,
        "donor_id": donor_id,
        "donation_id": donation["id"],
        "donation_status": donation["status"],
    }


def _force_status(donation_id: int, status: str) -> None:
    """Set status donasi langsung di DB (untuk menyiapkan state non-default)."""
    db = SessionLocal()
    try:
        don = db.query(Donation).filter(Donation.id == donation_id).first()
        don.status = status
        db.commit()
    finally:
        db.close()


# --- E-12 tests ---


def test_e12_release_held_donation(client):
    """E-12: held → released."""
    ctx = _setup_pet_donation(client, "release1")
    assert ctx["donation_status"] == "held"

    r = client.post(f"/api/donations/{ctx['donation_id']}/escrow/release")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "released"
    assert data["updated_at"] is not None


def test_e12_release_updates_raised(client):
    """Setelah release, pet.raised_amount naik."""
    ctx = _setup_pet_donation(client, "release2")

    r_before = client.get(f"/api/pets/{ctx['pet_id']}")
    assert r_before.json()["raised_amount"] == 0.0

    client.post(f"/api/donations/{ctx['donation_id']}/escrow/release")

    r_after = client.get(f"/api/pets/{ctx['pet_id']}")
    assert r_after.json()["raised_amount"] == 5.0


def test_e12_release_updates_donor_total(client):
    """Setelah release, donor.total_donated naik."""
    ctx = _setup_pet_donation(client, "release3")
    client.post(f"/api/donations/{ctx['donation_id']}/escrow/release")
    r = client.get(f"/api/donors/{ctx['donor_id']}")
    assert r.json()["total_donated"] == 5.0


def test_e12_cannot_release_pending(client):
    """E-12 pada donation pending → 409 INVALID_STATE_TRANSITION."""
    ctx = _setup_pet_donation(client, "pending1")
    _force_status(ctx["donation_id"], "pending")

    r = client.post(f"/api/donations/{ctx['donation_id']}/escrow/release")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def test_e12_cannot_release_already_released(client):
    """E-12 pada released → 409 (released = terminal)."""
    ctx = _setup_pet_donation(client, "release4")
    client.post(f"/api/donations/{ctx['donation_id']}/escrow/release")

    r = client.post(f"/api/donations/{ctx['donation_id']}/escrow/release")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def test_e12_donation_not_found(client):
    r = client.post("/api/donations/999999/escrow/release")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "DONATION_NOT_FOUND"


# --- E-13 tests ---


def test_e13_refund_held_donation(client):
    """E-13: held → refunded."""
    ctx = _setup_pet_donation(client, "refund1")
    r = client.post(f"/api/donations/{ctx['donation_id']}/escrow/refund")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "refunded"


def test_e13_refund_decreases_raised(client):
    """Refund held donation → raised tetap 0 (belum pernah released)."""
    ctx = _setup_pet_donation(client, "refund2")
    client.post(f"/api/donations/{ctx['donation_id']}/escrow/refund")
    r = client.get(f"/api/pets/{ctx['pet_id']}")
    assert r.json()["raised_amount"] == 0.0


def test_e13_cannot_refund_released(client):
    """E-13 pada released → 409 (released = terminal)."""
    ctx = _setup_pet_donation(client, "refund3")
    client.post(f"/api/donations/{ctx['donation_id']}/escrow/release")

    r = client.post(f"/api/donations/{ctx['donation_id']}/escrow/refund")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def test_e13_refund_confirmed_donation(client):
    """E-13 pada confirmed (mode non-escrow) → 200 refunded."""
    ctx = _setup_pet_donation(client, "refund4")
    _force_status(ctx["donation_id"], "confirmed")

    r = client.post(f"/api/donations/{ctx['donation_id']}/escrow/refund")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "refunded"


def test_e13_donation_not_found(client):
    r = client.post("/api/donations/999999/escrow/refund")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "DONATION_NOT_FOUND"


# --- Auto-funded tests (T-404) ---


def test_auto_funded_when_target_reached(client):
    """Dua release 5.0 dengan target 10.0 → pet.status menjadi 'funded'."""
    pet_id = _create_pet(client, "AutoFundPet", target_amount=10.0)
    donor_id = _create_donor(client, "AutoFundDonor")

    d1 = _create_held_donation(client, pet_id, donor_id, 5.0)["id"]
    d2 = _create_held_donation(client, pet_id, donor_id, 5.0)["id"]

    # Release pertama → raised=5.0, masih available
    client.post(f"/api/donations/{d1}/escrow/release")
    r1 = client.get(f"/api/pets/{pet_id}")
    assert r1.json()["raised_amount"] == 5.0
    assert r1.json()["status"] == "available"

    # Release kedua → raised=10.0 = target → funded
    client.post(f"/api/donations/{d2}/escrow/release")
    r2 = client.get(f"/api/pets/{pet_id}")
    assert r2.json()["raised_amount"] == 10.0
    assert r2.json()["status"] == "funded"


def test_auto_funded_guard_zero_target(client):
    """target_amount=0 → TIDAK auto-funded (guard P8)."""
    pet_id = _create_pet(client, "ZeroTargetPet", target_amount=0.0)
    donor_id = _create_donor(client, "ZeroTargetDonor")

    d1 = _create_held_donation(client, pet_id, donor_id, 5.0)["id"]
    client.post(f"/api/donations/{d1}/escrow/release")

    r = client.get(f"/api/pets/{pet_id}")
    assert r.json()["status"] == "available"
    assert r.json()["raised_amount"] == 5.0
