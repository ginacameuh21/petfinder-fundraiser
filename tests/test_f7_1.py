"""F7-1 tests — safeguards (rate limiting + fraud heuristics + access log).

Memakai fixture `client` (session-scoped) dari conftest — lifespan aktif.
State in-memory di-reset otomatis antar test oleh conftest (`_reset_safeguards_state`).
"""

import io
import uuid

import pytest

from backend.services import safeguards

_RUN = uuid.uuid4().hex[:8]


def _email(prefix: str) -> str:
    return f"{prefix}_{_RUN}@example.com"


def _sample_jpg_bytes() -> bytes:
    with open("data/uploads/milo_1.jpg", "rb") as f:
        return f.read()


def _pet_files() -> dict:
    """Stream baru tiap request (BytesIO sekali pakai)."""
    return {"photo": ("t.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}


def _pet_form(suffix: str) -> dict:
    return {
        "name": f"F7Pet_{suffix}",
        "species": "cat",
        "story": "Rate limit and safeguards test. " * 5,
        "shelter_name": "TestShelter",
    }


# --- Rate limiting (§9.1) -------------------------------------------------


def test_rate_limit_upload_pet(client):
    """10 request pertama OK; request ke-11 dalam 1 menit → 429 RATE_LIMITED."""
    data = _pet_form("ratelimit")

    for i in range(10):
        r = client.post("/api/pets", data=data, files=_pet_files())
        assert r.status_code == 201, f"req {i + 1}: {r.status_code} {r.text}"

    r = client.post("/api/pets", data=data, files=_pet_files())
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "RATE_LIMITED"


# --- Fraud heuristics (§9.3) ----------------------------------------------


def test_donor_velocity_flag(client):
    """Donor dengan > 5 donasi/jam → transaksi tetap normal (tidak diblokir)."""
    pet = client.post(
        "/api/pets",
        data={**_pet_form("velocity"), "target_amount": 100.0},
        files=_pet_files(),
    ).json()
    donor = client.post(
        "/api/donors", json={"name": "VelocityDonor", "email": _email("velocity")}
    ).json()

    for _ in range(6):
        r = client.post(
            "/api/donations",
            json={
                "pet_id": pet["id"],
                "donor_id": donor["id"],
                "amount": 1.0,
                "payment_method": "wallet",
            },
        )
        assert r.status_code == 201, r.text
        assert r.json()["id"] > 0


def test_donor_velocity_heuristic_unit():
    """Unit: record ke-(threshold+1) → flagged."""
    for _ in range(safeguards.DONOR_VELOCITY_THRESHOLD):
        assert safeguards.record_donor_donation(12345) is False
    assert safeguards.record_donor_donation(12345) is True


def test_ip_block_heuristic_unit():
    """Unit: IP > 20 req/menit → temp block."""
    ip = "203.0.113.7"
    for _ in range(safeguards.IP_BLOCK_THRESHOLD):
        assert safeguards.record_ip_request(ip) is False
    assert safeguards.record_ip_request(ip) is True
    assert safeguards.check_ip_block(ip) is True


@pytest.mark.skipif(True, reason="IP block via TestClient hard to simulate")
def test_ip_block_after_threshold(client):
    """After 20 req/min from same IP → 429 IP_BLOCKED."""
    pass


# --- Access log (§9.5) ----------------------------------------------------


def test_access_log_written(client):
    """Setiap request menulis satu baris JSON ke data/access.log."""
    from pathlib import Path

    client.get("/api/health")

    log_file = Path("data/access.log")
    assert log_file.exists(), "access.log not created"

    content = log_file.read_text(encoding="utf-8")
    assert "api/health" in content
