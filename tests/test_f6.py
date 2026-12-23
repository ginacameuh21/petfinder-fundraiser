"""F6 tests — BTC simulation (E-14/E-15/E-16).

Memakai fixture `client` (session-scoped) dari conftest — lifespan aktif.
Semua endpoint btc digate di belakang settings.ENABLE_SIMULATION.
"""

import io
import uuid

import pytest

_RUN = uuid.uuid4().hex[:8]


def _email(prefix: str) -> str:
    return f"{prefix}_{_RUN}@example.com"


def _sample_jpg_bytes():
    with open("data/uploads/milo_1.jpg", "rb") as f:
        return f.read()


def _setup_pet_donor(client, suffix):
    files = {"photo": ("t.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
    r_pet = client.post(
        "/api/pets",
        data={
            "name": f"F6Pet_{suffix}",
            "species": "cat",
            "story": "Test BTC donation flow. " * 5,
            "shelter_name": "TestShelter",
            "target_amount": 100.0,
        },
        files=files,
    )
    assert r_pet.status_code == 201, r_pet.text
    pet_id = r_pet.json()["id"]

    r_donor = client.post(
        "/api/donors",
        json={"name": f"F6Donor_{suffix}", "email": _email(f"f6_{suffix}")},
    )
    assert r_donor.status_code == 201, r_donor.text
    donor_id = r_donor.json()["id"]
    return pet_id, donor_id


# --- E-14: create BTC deposit ---------------------------------------------


def test_e14_create_btc_deposit(client):
    pet_id, donor_id = _setup_pet_donor(client, "e14a")
    r = client.post(
        "/api/btc/deposit",
        json={"donor_id": donor_id, "pet_id": pet_id, "amount_rm": 5.0},
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["tx_hash"].startswith("sim_")
    assert data["btc_address"].startswith("bc1q-sim-")
    assert data["status"] == "pending"
    assert data["is_simulated"] is True
    assert abs(data["amount_btc_sim"] - 5.0 / 300000) < 1e-8


def test_e14_amount_out_of_range(client):
    pet_id, donor_id = _setup_pet_donor(client, "e14oor")
    r = client.post(
        "/api/btc/deposit",
        json={"donor_id": donor_id, "pet_id": pet_id, "amount_rm": 500.0},
    )
    assert r.status_code == 422


def test_e14_pet_not_found(client):
    _, donor_id = _setup_pet_donor(client, "e14p")
    r = client.post(
        "/api/btc/deposit",
        json={"donor_id": donor_id, "pet_id": 999999, "amount_rm": 5.0},
    )
    assert r.status_code == 404


def test_e14_donor_not_found(client):
    pet_id, _ = _setup_pet_donor(client, "e14d")
    r = client.post(
        "/api/btc/deposit",
        json={"donor_id": 999999, "pet_id": pet_id, "amount_rm": 5.0},
    )
    assert r.status_code == 404


def test_e14_simulation_disabled(client, monkeypatch):
    """ENABLE_SIMULATION=false → 403 SIMULATION_DISABLED."""
    from backend.config import settings

    pet_id, donor_id = _setup_pet_donor(client, "e14disabled")
    monkeypatch.setattr(settings, "ENABLE_SIMULATION", False)
    r = client.post(
        "/api/btc/deposit",
        json={"donor_id": donor_id, "pet_id": pet_id, "amount_rm": 5.0},
    )
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "SIMULATION_DISABLED"


# --- E-15: status ---------------------------------------------------------


def test_e15_status_pending(client):
    pet_id, donor_id = _setup_pet_donor(client, "e15a")
    r_dep = client.post(
        "/api/btc/deposit",
        json={"donor_id": donor_id, "pet_id": pet_id, "amount_rm": 5.0},
    )
    tx = r_dep.json()["tx_hash"]

    r = client.get(f"/api/btc/status/{tx}")
    assert r.status_code == 200
    assert r.json()["status"] == "pending"
    assert r.json()["confirmations_sim"] == 0


def test_e15_tx_not_found(client):
    r = client.get("/api/btc/status/sim_doesnotexist")
    assert r.status_code == 404


# --- E-16: confirm --------------------------------------------------------


def test_e16_confirm_pending(client):
    """E-16 pending → confirmed (atau held bila escrow aktif)."""
    pet_id, donor_id = _setup_pet_donor(client, "e16a")
    r_dep = client.post(
        "/api/btc/deposit",
        json={"donor_id": donor_id, "pet_id": pet_id, "amount_rm": 5.0},
    )
    tx = r_dep.json()["tx_hash"]

    r = client.post(f"/api/btc/confirm/{tx}")
    assert r.status_code == 200
    assert r.json()["status"] in ("held", "confirmed")


def test_e16_confirm_already_confirmed(client):
    """Tidak bisa confirm dua kali."""
    pet_id, donor_id = _setup_pet_donor(client, "e16b")
    r_dep = client.post(
        "/api/btc/deposit",
        json={"donor_id": donor_id, "pet_id": pet_id, "amount_rm": 5.0},
    )
    tx = r_dep.json()["tx_hash"]
    assert client.post(f"/api/btc/confirm/{tx}").status_code == 200

    r = client.post(f"/api/btc/confirm/{tx}")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def test_e16_tx_not_found(client):
    r = client.post("/api/btc/confirm/sim_doesnotexist")
    assert r.status_code == 404


# --- End-to-end BTC flow --------------------------------------------------


def test_btc_full_flow(client):
    """deposit → confirm → status mapping → release via escrow."""
    pet_id, donor_id = _setup_pet_donor(client, "btcflow")

    # 1. Create deposit
    r_dep = client.post(
        "/api/btc/deposit",
        json={"donor_id": donor_id, "pet_id": pet_id, "amount_rm": 5.0},
    )
    assert r_dep.status_code == 201
    tx = r_dep.json()["tx_hash"]
    donation_id = r_dep.json()["id"]

    # 2. Status pending
    assert client.get(f"/api/btc/status/{tx}").json()["status"] == "pending"

    # 3. Confirm (E-16) → held (escrow mode)
    r_conf = client.post(f"/api/btc/confirm/{tx}")
    assert r_conf.status_code == 200
    assert r_conf.json()["status"] == "held"

    # 4. Status mapping held → confirmed
    r_st2 = client.get(f"/api/btc/status/{tx}")
    assert r_st2.json()["status"] == "confirmed"
    assert r_st2.json()["confirmations_sim"] == 3

    # 5. Release via escrow endpoint standar
    r_rel = client.post(f"/api/donations/{donation_id}/escrow/release")
    assert r_rel.status_code == 200, r_rel.text

    # 6. Status tetap confirmed (released → confirmed)
    assert client.get(f"/api/btc/status/{tx}").json()["status"] == "confirmed"

    # 7. raised_amount bertambah
    pet = client.get(f"/api/pets/{pet_id}").json()
    assert pet["raised_amount"] >= 5.0
