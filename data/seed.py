"""Seed data dummy untuk testing (idempotent).

Jalankan setelah init_db:
    python data/seed.py

Jika data sudah ada, script akan skip (tidak error UNIQUE).
Skor ML sengaja dibiarkan NULL (akan diisi pada F2).
"""

from __future__ import annotations

import sys
from pathlib import Path

# Pastikan root proyek ada di sys.path saat dijalankan sebagai `python data/seed.py`.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import func, select  # noqa: E402

from backend.db.init_db import init_db  # noqa: E402
from backend.db.models import Donor, Pet  # noqa: E402
from backend.db.session import SessionLocal  # noqa: E402

PETS = [
    dict(
        name="Milo",
        species="cat",
        breed="Domestic Shorthair",
        age_months=8,
        gender="male",
        location="Kuala Lumpur",
        story="Milo was found near a busy road with a minor wound on his paw and needs care.",
        photo_path="uploads/milo.jpg",
        shelter_name="PawShelter KL",
        shelter_contact="03-1234 5678",
        medical_condition="injured",
        days_in_shelter=12,
        target_amount=300.0,
    ),
    dict(
        name="Bella",
        species="dog",
        breed="Mixed Breed",
        age_months=36,
        gender="female",
        location="Penang",
        story="Bella is a friendly and healthy dog who loves people and is ready for adoption.",
        photo_path="uploads/bella.jpg",
        shelter_name="Penang Strays",
        shelter_contact="04-8888 1111",
        medical_condition="healthy",
        days_in_shelter=5,
        target_amount=200.0,
    ),
    dict(
        name="Rocky",
        species="dog",
        breed="German Shepherd",
        age_months=60,
        gender="male",
        location="Johor Bahru",
        story="Rocky is in critical condition after an accident and urgently needs surgery.",
        photo_path="uploads/rocky.jpg",
        shelter_name="JB Animal Rescue",
        shelter_contact="07-2222 3333",
        medical_condition="critical",
        days_in_shelter=40,
        target_amount=800.0,
    ),
    dict(
        name="Coco",
        species="cat",
        breed="Siamese",
        age_months=4,
        gender="female",
        location="Selangor",
        story="Coco is a playful healthy kitten rescued from a drain and looking for a home.",
        photo_path="uploads/coco.jpg",
        shelter_name="PawShelter KL",
        shelter_contact="03-1234 5678",
        medical_condition="healthy",
        days_in_shelter=2,
        target_amount=150.0,
    ),
    dict(
        name="Shadow",
        species="other",
        breed="Holland Lop Rabbit",
        age_months=14,
        gender="unknown",
        location="Ipoh",
        story="Shadow the rabbit has an injured leg and requires ongoing veterinary treatment.",
        photo_path="uploads/shadow.jpg",
        shelter_name="Ipoh Pet Haven",
        shelter_contact="05-7777 2222",
        medical_condition="injured",
        days_in_shelter=20,
        target_amount=250.0,
    ),
]

DONORS = [
    dict(
        name="Aisyah Rahman",
        email="aisyah@example.com",
        wallet_address="0xSIM4f3a1c9b7e2d",
        preferred_species="cat",
        preferred_cause="medical",
        total_donated=0.0,
    ),
    dict(
        name="Daniel Tan",
        email="daniel@example.com",
        wallet_address=None,
        preferred_species=None,
        preferred_cause=None,
        total_donated=0.0,
    ),
]


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        pet_count = db.scalar(select(func.count()).select_from(Pet)) or 0
        if pet_count == 0:
            db.add_all([Pet(**p) for p in PETS])
            print(f"Inserted {len(PETS)} pets.")
        else:
            print(f"Pets already present ({pet_count}); skip.")

        donor_count = db.scalar(select(func.count()).select_from(Donor)) or 0
        if donor_count == 0:
            db.add_all([Donor(**d) for d in DONORS])
            print(f"Inserted {len(DONORS)} donors.")
        else:
            print(f"Donors already present ({donor_count}); skip.")

        db.commit()

        pets_total = db.scalar(select(func.count()).select_from(Pet))
        donors_total = db.scalar(select(func.count()).select_from(Donor))
        print(f"Seed done — pets={pets_total}, donors={donors_total}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
