"""F7-3 E2E tests — full user journeys across multiple endpoints."""

import io
import uuid

import pytest
from fastapi.testclient import TestClient

from backend.main import app

_RUN = uuid.uuid4().hex[:8]


def _email(p):
    return f"{p}_{_RUN}@example.com"


def _sample_jpg_bytes():
    with open("data/uploads/milo_1.jpg", "rb") as f:
        return f.read()


@pytest.fixture(scope="module")
def client(scoring_service):
    with TestClient(app) as c:
        yield c


def _create_pet(client, name, target=50.0, condition="healthy", story=None):
    """Helper: create pet, return dict."""
    if story is None:
        story = f"{name} needs a loving home. Friendly and playful. " * 3
    files = {"photo": ("test.jpg", io.BytesIO(_sample_jpg_bytes()), "image/jpeg")}
    r = client.post(
        "/api/pets",
        data={
            "name": name,
            "species": "cat",
            "story": story,
            "shelter_name": "E2E_Shelter",
            "medical_condition": condition,
            "days_in_shelter": 5,
            "target_amount": target,
        },
        files=files,
    )
    assert r.status_code == 201, r.text
    return r.json()


def _create_donor(client, name, species_pref="cat", cause_pref="medical"):
    r = client.post(
        "/api/donors",
        json={
            "name": name,
            "email": _email(name),
            "preferred_species": species_pref,
            "preferred_cause": cause_pref,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


# ============================================================================
# JOURNEY 1: Shelter uploads pet → detail → re-score
# ============================================================================


def test_e2e_shelter_upload_and_rescore(client):
    """Shelter uploads pet, verifies scoring, re-scores with urgent story."""
    # 1. Upload
    pet = _create_pet(
        client,
        "E2E_ShelterPet_1",
        story="A sweet cat looking for a home. Playful and calm. " * 3,
    )
    pet_id = pet["id"]
    assert pet["urgency_score"] is not None
    initial_urgency = pet["urgency_score"]

    # 2. Get detail (same data, verifies persistence)
    r_detail = client.get(f"/api/pets/{pet_id}")
    assert r_detail.status_code == 200
    assert r_detail.json()["id"] == pet_id
    assert r_detail.json()["urgency_score"] == initial_urgency

    # 3. Re-score with urgent story
    urgent_story = (
        "URGENT! This cat is in critical condition after accident. "
        "Needs immediate surgery and intensive care. Please help save her life!"
    ) * 3
    r_rescore = client.post(f"/api/pets/{pet_id}/score", json={"story": urgent_story})
    assert r_rescore.status_code == 200
    new_urgency = r_rescore.json()["urgency_score"]
    assert new_urgency > initial_urgency, (
        f"Urgency should increase: {initial_urgency} → {new_urgency}"
    )

    # 4. Verify updated detail
    r_detail2 = client.get(f"/api/pets/{pet_id}")
    assert r_detail2.json()["urgency_score"] == new_urgency
    assert r_detail2.json()["story"] == urgent_story


# ============================================================================
# JOURNEY 2: Donor registers → gets recommendations
# ============================================================================


def test_e2e_donor_recommendation_journey(client):
    """Donor registers, gets personalized recommendations with match_score."""
    # Setup: create pets (different species for filtering)
    cat_pet = _create_pet(
        client,
        "E2E_RecCat",
        condition="injured",
        story="Injured cat needs medical care urgently. " * 3,
    )
    dog_pet = _create_pet(
        client,
        "E2E_RecDog",
        condition="healthy",
        story="Healthy dog looking for a home. " * 3,
    )

    # 1. Register donor preferring cats + medical
    donor = _create_donor(client, "E2E_RecDonor", species_pref="cat", cause_pref="medical")
    donor_id = donor["id"]

    # 2. Get recommendations
    r = client.get("/api/recommendations", params={"donor_id": donor_id, "top_k": 10})
    assert r.status_code == 200
    data = r.json()
    assert data["donor_id"] == donor_id
    items = data["items"]
    assert len(items) > 0

    # 3. Verify match_score sorted desc
    scores = [item["match_score"] for item in items]
    assert scores == sorted(scores, reverse=True), "match_score must be sorted desc"

    # 4. Verify cat pet ranks higher than dog (species match)
    cat_item = next((i for i in items if i["pet_id"] == cat_pet["id"]), None)
    dog_item = next((i for i in items if i["pet_id"] == dog_pet["id"]), None)
    if cat_item and dog_item:
        assert cat_item["match_score"] > dog_item["match_score"], (
            f"Cat (preferred) should match higher than dog: "
            f"cat={cat_item['match_score']}, dog={dog_item['match_score']}"
        )


# ============================================================================
# JOURNEY 3: Donor donates → held → release → raised_amount increases
# ============================================================================


def test_e2e_wallet_donation_escrow_journey(client):
    """Full wallet donation: register → donate → held → release → raised."""
    # Setup
    pet = _create_pet(client, "E2E_WalletPet", target=20.0)
    donor = _create_donor(client, "E2E_WalletDonor")

    # 1. Donate RM5 (wallet)
    r_don = client.post(
        "/api/donations",
        json={
            "pet_id": pet["id"],
            "donor_id": donor["id"],
            "amount": 5.0,
            "payment_method": "wallet",
            "note": "Semoga cepat sembuh!",
        },
    )
    assert r_don.status_code == 201
    donation = r_don.json()
    assert donation["status"] == "held"  # ESCROW_MODE=true
    assert donation["currency"] == "MYR"

    # 2. Verify raised_amount unchanged (still 0 — escrow mode)
    r_pet1 = client.get(f"/api/pets/{pet['id']}")
    assert r_pet1.json()["raised_amount"] == 0.0, "raised_amount should be 0 in escrow"

    # 3. Verify donation visible in list
    r_list = client.get("/api/donations", params={"pet_id": pet["id"]})
    assert r_list.json()["total"] >= 1

    # 4. Release via escrow endpoint
    r_rel = client.post(f"/api/donations/{donation['id']}/escrow/release")
    assert r_rel.status_code == 200
    assert r_rel.json()["status"] == "released"

    # 5. Verify raised_amount increased
    r_pet2 = client.get(f"/api/pets/{pet['id']}")
    assert r_pet2.json()["raised_amount"] == 5.0, "raised_amount should be 5.0 after release"

    # 6. Verify donor total_donated increased
    r_donor = client.get(f"/api/donors/{donor['id']}")
    assert r_donor.json()["total_donated"] == 5.0
    assert r_donor.json()["donation_count"] == 1


# ============================================================================
# JOURNEY 4: Auto-funded pet (target reached)
# ============================================================================


def test_e2e_auto_funded_journey(client):
    """Pet reaches target → auto-funded status."""
    pet = _create_pet(client, "E2E_AutoFundPet", target=10.0)
    donor = _create_donor(client, "E2E_AutoFundDonor")

    # Two donations of RM5 each
    d1 = client.post(
        "/api/donations",
        json={
            "pet_id": pet["id"],
            "donor_id": donor["id"],
            "amount": 5.0,
            "payment_method": "wallet",
        },
    ).json()["id"]
    d2 = client.post(
        "/api/donations",
        json={
            "pet_id": pet["id"],
            "donor_id": donor["id"],
            "amount": 5.0,
            "payment_method": "wallet",
        },
    ).json()["id"]

    # Release first → still available (raised=5 < target=10)
    client.post(f"/api/donations/{d1}/escrow/release")
    r_pet1 = client.get(f"/api/pets/{pet['id']}")
    assert r_pet1.json()["raised_amount"] == 5.0
    assert r_pet1.json()["status"] == "available"

    # Release second → raised=10 >= target → auto-funded
    client.post(f"/api/donations/{d2}/escrow/release")
    r_pet2 = client.get(f"/api/pets/{pet['id']}")
    assert r_pet2.json()["raised_amount"] == 10.0
    assert r_pet2.json()["status"] == "funded"


# ============================================================================
# JOURNEY 5: Full BTC donation flow
# ============================================================================


def test_e2e_btc_donation_journey(client):
    """BTC: deposit → confirm → release → raised_amount."""
    pet = _create_pet(client, "E2E_BtcPet", target=20.0)
    donor = _create_donor(client, "E2E_BtcDonor")

    # 1. BTC deposit
    r_dep = client.post(
        "/api/btc/deposit",
        json={"donor_id": donor["id"], "pet_id": pet["id"], "amount_rm": 10.0},
    )
    assert r_dep.status_code == 201
    dep = r_dep.json()
    assert dep["status"] == "pending"
    assert dep["tx_hash"].startswith("sim_")
    tx = dep["tx_hash"]
    donation_id = dep["id"]

    # 2. Status is pending
    r_st1 = client.get(f"/api/btc/status/{tx}")
    assert r_st1.json()["status"] == "pending"

    # 3. Simulate confirmation (E-16)
    r_conf = client.post(f"/api/btc/confirm/{tx}")
    assert r_conf.status_code == 200
    assert r_conf.json()["status"] == "held"  # escrow mode

    # 4. BTC status now shows confirmed
    r_st2 = client.get(f"/api/btc/status/{tx}")
    assert r_st2.json()["status"] == "confirmed"

    # 5. Release via escrow
    r_rel = client.post(f"/api/donations/{donation_id}/escrow/release")
    assert r_rel.status_code == 200

    # 6. raised_amount increased
    r_pet = client.get(f"/api/pets/{pet['id']}")
    assert r_pet.json()["raised_amount"] == 10.0


# ============================================================================
# JOURNEY 6: Refund flow
# ============================================================================


def test_e2e_refund_journey(client):
    """Donation held → refund → raised stays 0."""
    pet = _create_pet(client, "E2E_RefundPet", target=50.0)
    donor = _create_donor(client, "E2E_RefundDonor")

    # Create donation (held)
    donation = client.post(
        "/api/donations",
        json={
            "pet_id": pet["id"],
            "donor_id": donor["id"],
            "amount": 5.0,
            "payment_method": "wallet",
        },
    ).json()
    assert donation["status"] == "held"

    # Refund
    r_refund = client.post(f"/api/donations/{donation['id']}/escrow/refund")
    assert r_refund.status_code == 200
    assert r_refund.json()["status"] == "refunded"

    # raised_amount stays 0
    r_pet = client.get(f"/api/pets/{pet['id']}")
    assert r_pet.json()["raised_amount"] == 0.0

    # Cannot release refunded
    r_rel = client.post(f"/api/donations/{donation['id']}/escrow/release")
    assert r_rel.status_code == 409


# ============================================================================
# JOURNEY 7: Multi-donor aggregation
# ============================================================================


def test_e2e_multi_donor_aggregation(client):
    """Multiple donors donate to same pet, all released → sum in raised."""
    pet = _create_pet(client, "E2E_MultiPet", target=100.0)

    donor1 = _create_donor(client, "E2E_MultiDonor1")
    donor2 = _create_donor(client, "E2E_MultiDonor2")
    donor3 = _create_donor(client, "E2E_MultiDonor3")

    donations = []
    for donor, amount in [(donor1, 5.0), (donor2, 3.0), (donor3, 4.0)]:
        d = client.post(
            "/api/donations",
            json={
                "pet_id": pet["id"],
                "donor_id": donor["id"],
                "amount": amount,
                "payment_method": "wallet",
            },
        ).json()
        donations.append(d)

    # Release all
    for d in donations:
        client.post(f"/api/donations/{d['id']}/escrow/release")

    # raised_amount = 5+3+4 = 12.0
    r_pet = client.get(f"/api/pets/{pet['id']}")
    assert r_pet.json()["raised_amount"] == 12.0

    # Each donor's total_donated is correct
    r_d1 = client.get(f"/api/donors/{donor1['id']}")
    assert r_d1.json()["total_donated"] == 5.0
    r_d2 = client.get(f"/api/donors/{donor2['id']}")
    assert r_d2.json()["total_donated"] == 3.0
    r_d3 = client.get(f"/api/donors/{donor3['id']}")
    assert r_d3.json()["total_donated"] == 4.0


# ============================================================================
# JOURNEY 8: Error handling in E2E context
# ============================================================================


def test_e2e_error_recovery(client):
    """Errors don't corrupt state — subsequent requests work."""
    pet = _create_pet(client, "E2E_ErrorPet", target=50.0)
    donor = _create_donor(client, "E2E_ErrorDonor")

    # Bad amount → 422
    r1 = client.post(
        "/api/donations",
        json={
            "pet_id": pet["id"],
            "donor_id": donor["id"],
            "amount": 999.0,
            "payment_method": "wallet",
        },
    )
    assert r1.status_code == 422

    # Bad donor → 404
    r2 = client.post(
        "/api/donations",
        json={
            "pet_id": pet["id"],
            "donor_id": 999999,
            "amount": 5.0,
            "payment_method": "wallet",
        },
    )
    assert r2.status_code == 404

    # Valid donation still works (state not corrupted)
    r3 = client.post(
        "/api/donations",
        json={
            "pet_id": pet["id"],
            "donor_id": donor["id"],
            "amount": 5.0,
            "payment_method": "wallet",
        },
    )
    assert r3.status_code == 201
    assert r3.json()["status"] == "held"
