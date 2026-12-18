"""Full API flow evidence — upload → donor → recommend → donate → release.

Usage (backend harus berjalan di localhost:8000):
    .venv\\Scripts\\python.exe scripts\\api_flow.py
"""

import os
import uuid

import httpx

BASE = os.environ.get("PAWFUND_BASE", "http://localhost:8000")
RUN = uuid.uuid4().hex[:8]


def main():
    client = httpx.Client(timeout=30.0)

    print("=== PawFund full API flow ===")
    print(f"run_id: {RUN}\n")

    # 1. Upload pet (multipart)
    with open("data/uploads/milo.jpg", "rb") as f:
        photo = f.read()
    r = client.post(
        f"{BASE}/api/pets",
        data={
            "name": f"FlowPet_{RUN}",
            "species": "cat",
            "story": "A gentle cat rescued from the street, needs medical care. " * 2,
            "shelter_name": "FlowShelter",
            "medical_condition": "injured",
            "days_in_shelter": 12,
            "target_amount": "20.0",
        },
        files={"photo": ("milo.jpg", photo, "image/jpeg")},
    )
    print(f"[1] POST /api/pets                 → {r.status_code}")
    pet = r.json()
    pet_id = pet["id"]
    print(f"    pet_id={pet_id}  urgency={pet['urgency_score']}  status={pet['status']}")

    # 2. Register donor
    r = client.post(
        f"{BASE}/api/donors",
        json={
            "name": f"FlowDonor_{RUN}",
            "email": f"flow_{RUN}@example.com",
            "preferred_species": "cat",
            "preferred_cause": "medical",
        },
    )
    print(f"[2] POST /api/donors               → {r.status_code}")
    donor_id = r.json()["id"]
    print(f"    donor_id={donor_id}")

    # 3. Recommendations
    r = client.get(
        f"{BASE}/api/recommendations", params={"donor_id": donor_id, "top_k": 5}
    )
    print(f"[3] GET  /api/recommendations      → {r.status_code}")
    items = r.json()["items"]
    print(f"    {len(items)} recommendations, top match_score={items[0]['match_score'] if items else 'n/a'}")

    # 4. Donate (wallet) → held
    r = client.post(
        f"{BASE}/api/donations",
        json={
            "pet_id": pet_id,
            "donor_id": donor_id,
            "amount": 5.0,
            "payment_method": "wallet",
            "note": "Get well soon!",
        },
    )
    print(f"[4] POST /api/donations            → {r.status_code}")
    donation = r.json()
    donation_id = donation["id"]
    print(f"    donation_id={donation_id}  status={donation['status']}  currency={donation['currency']}")

    # 5. Pet detail (raised still 0 — escrow)
    r = client.get(f"{BASE}/api/pets/{pet_id}")
    print(f"[5] GET  /api/pets/{{id}}            → {r.status_code}")
    print(f"    raised_amount={r.json()['raised_amount']} (escrow: not yet released)")

    # 6. Release escrow
    r = client.post(f"{BASE}/api/donations/{donation_id}/escrow/release")
    print(f"[6] POST /api/donations/{{id}}/escrow/release → {r.status_code}")
    print(f"    status={r.json()['status']}")

    # 7. Pet detail (raised = 5.0)
    r = client.get(f"{BASE}/api/pets/{pet_id}")
    print(f"[7] GET  /api/pets/{{id}}            → {r.status_code}")
    print(f"    raised_amount={r.json()['raised_amount']}")

    # 8. Donor profile
    r = client.get(f"{BASE}/api/donors/{donor_id}")
    print(f"[8] GET  /api/donors/{{id}}          → {r.status_code}")
    print(f"    total_donated={r.json()['total_donated']}  donation_count={r.json()['donation_count']}")

    client.close()
    print("\n=== flow complete ===")


if __name__ == "__main__":
    main()
