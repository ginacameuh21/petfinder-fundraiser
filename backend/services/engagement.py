"""Community engagement → funding.

Aksi komunitas donatur yang TERVERIFIKASI (share hewan, melengkapi profil, donasi
berulang) mengubah engagement menjadi **dana sponsor** (simulasi) yang dibukukan
ke `pets.raised_amount`, plus **poin** untuk gamifikasi.

Anti-abuse (Community Engagement Award): setiap percobaan dicatat (credited/rejected)
dan disaring berlapis:
  - dedupe: aksi sama (donor+jenis+hewán) dalam 24 jam ditolak;
  - cap harian per-donor dan per-klien (hash IP);
  - pool dana sponsor terbatas — habis → ditolak (bukan dana tak terbatas).
"""

from __future__ import annotations

import hashlib
import logging

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.db.models import Donor, EngagementEvent, Pet

logger = logging.getLogger(__name__)

# Aturan per jenis aksi: dana sponsor (RM) + poin.
ACTION_RULES: dict[str, dict] = {
    "share_pet": {"contribution_myr": 0.50, "points": 5, "needs_pet": True},
    "complete_profile": {"contribution_myr": 1.00, "points": 10, "needs_pet": False},
    "recurring_donation": {"contribution_myr": 1.50, "points": 15, "needs_pet": False},
}

# Total dana sponsor yang tersedia (simulasi). Menjaga agar tak "tak terbatas".
SPONSOR_POOL_MYR = 500.0

DEDUPE_WINDOW_HOURS = 24
DONOR_DAILY_CAP = 10  # aksi credited per donatur / 24 jam
CLIENT_DAILY_CAP = 20  # aksi credited per klien (hash IP) / 24 jam


def client_key_for(ip: str | None) -> str | None:
    """Hash IP (bukan simpan IP mentah) untuk cap per-klien."""
    if not ip:
        return None
    return hashlib.sha256(ip.encode("utf-8")).hexdigest()[:16]


def _window(hours: int):
    """Ekspresi SQLite `datetime('now','-N hours')` — samakan format dengan created_at."""
    return func.datetime("now", f"-{hours} hours")


def sponsor_pool_used(db: Session) -> float:
    """Total dana sponsor yang sudah dibukukan (hanya yang credited)."""
    total = (
        db.query(func.coalesce(func.sum(EngagementEvent.contribution_myr), 0.0))
        .filter(EngagementEvent.status == "credited")
        .scalar()
    )
    return float(total or 0.0)


def sponsor_pool_remaining(db: Session) -> float:
    return max(0.0, SPONSOR_POOL_MYR - sponsor_pool_used(db))


def _log_rejected(
    db: Session,
    donor_id: int,
    action_type: str,
    pet_id: int | None,
    reason: str,
    client_key: str | None,
) -> None:
    db.add(
        EngagementEvent(
            donor_id=donor_id,
            pet_id=pet_id,
            action_type=action_type,
            contribution_myr=0.0,
            points=0,
            status="rejected",
            reject_reason=reason,
            client_key=client_key,
        )
    )
    db.commit()


def record_action(
    db: Session,
    donor_id: int,
    action_type: str,
    pet_id: int | None = None,
    client_key: str | None = None,
) -> dict:
    """Rekam aksi komunitas terverifikasi; kembalikan hasil (credited/rejected)."""
    rule = ACTION_RULES.get(action_type)
    if rule is None:
        return {"status": "rejected", "reason": "UNKNOWN_ACTION", "action_type": action_type}

    if db.query(Donor).filter(Donor.id == donor_id).first() is None:
        return {"status": "rejected", "reason": "DONOR_NOT_FOUND", "action_type": action_type}

    if rule["needs_pet"]:
        if pet_id is None:
            return {"status": "rejected", "reason": "PET_REQUIRED", "action_type": action_type}
        if db.query(Pet).filter(Pet.id == pet_id).first() is None:
            return {"status": "rejected", "reason": "PET_NOT_FOUND", "action_type": action_type}
    else:
        pet_id = None

    # 1) Dedupe: aksi sama dalam window ditolak (kecuali donasi berulang yang
    #    memang berulang secara desain — tetap dibatasi cap harian di bawah).
    if action_type != "recurring_donation":
        dup = (
            db.query(EngagementEvent)
            .filter(
                EngagementEvent.donor_id == donor_id,
                EngagementEvent.action_type == action_type,
                EngagementEvent.pet_id.is_(pet_id) if pet_id is None else EngagementEvent.pet_id == pet_id,
                EngagementEvent.status == "credited",
                EngagementEvent.created_at >= _window(DEDUPE_WINDOW_HOURS),
            )
            .first()
        )
        if dup is not None:
            _log_rejected(db, donor_id, action_type, pet_id, "DUPLICATE", client_key)
            return {"status": "rejected", "reason": "DUPLICATE", "action_type": action_type}

    # 2) Cap harian per-donor.
    donor_count = (
        db.query(EngagementEvent)
        .filter(
            EngagementEvent.donor_id == donor_id,
            EngagementEvent.status == "credited",
            EngagementEvent.created_at >= _window(24),
        )
        .count()
    )
    if donor_count >= DONOR_DAILY_CAP:
        _log_rejected(db, donor_id, action_type, pet_id, "DONOR_DAILY_CAP", client_key)
        return {"status": "rejected", "reason": "DONOR_DAILY_CAP", "action_type": action_type}

    # 3) Cap harian per-klien (hash IP) — menahan satu klien membanjiri sistem.
    if client_key is not None:
        client_count = (
            db.query(EngagementEvent)
            .filter(
                EngagementEvent.client_key == client_key,
                EngagementEvent.status == "credited",
                EngagementEvent.created_at >= _window(24),
            )
            .count()
        )
        if client_count >= CLIENT_DAILY_CAP:
            _log_rejected(db, donor_id, action_type, pet_id, "CLIENT_DAILY_CAP", client_key)
            return {"status": "rejected", "reason": "CLIENT_DAILY_CAP", "action_type": action_type}

    # 4) Pool dana sponsor terbatas.
    remaining = sponsor_pool_remaining(db)
    contribution = float(rule["contribution_myr"])
    if contribution > remaining:
        _log_rejected(db, donor_id, action_type, pet_id, "SPONSOR_POOL_EXHAUSTED", client_key)
        return {
            "status": "rejected",
            "reason": "SPONSOR_POOL_EXHAUSTED",
            "action_type": action_type,
        }

    # Credited: catat + bukukan dana ke hewan (bila terkait).
    event = EngagementEvent(
        donor_id=donor_id,
        pet_id=pet_id,
        action_type=action_type,
        contribution_myr=contribution,
        points=int(rule["points"]),
        status="credited",
        client_key=client_key,
    )
    db.add(event)

    if pet_id is not None:
        pet = db.query(Pet).filter(Pet.id == pet_id).first()
        if pet is not None:
            pet.raised_amount = float(pet.raised_amount or 0.0) + contribution

    db.commit()
    db.refresh(event)

    return {
        "status": "credited",
        "action_type": action_type,
        "pet_id": pet_id,
        "contribution_myr": contribution,
        "points": int(rule["points"]),
        "sponsor_pool_remaining": round(sponsor_pool_remaining(db), 2),
    }


def engagement_points(db: Session, donor_id: int) -> int:
    """Total poin dari aksi terverifikasi (untuk gamifikasi)."""
    total = (
        db.query(func.coalesce(func.sum(EngagementEvent.points), 0))
        .filter(
            EngagementEvent.donor_id == donor_id,
            EngagementEvent.status == "credited",
        )
        .scalar()
    )
    return int(total or 0)


def engagement_summary(db: Session, donor_id: int) -> dict:
    """Ringkasan engagement donatur + sisa pool dana sponsor."""
    statuses = ("credited",)
    actions, contribution, points = (
        db.query(
            func.count(EngagementEvent.id),
            func.coalesce(func.sum(EngagementEvent.contribution_myr), 0.0),
            func.coalesce(func.sum(EngagementEvent.points), 0),
        )
        .filter(
            EngagementEvent.donor_id == donor_id,
            EngagementEvent.status.in_(statuses),
        )
        .one()
    )
    rejected = (
        db.query(EngagementEvent)
        .filter(
            EngagementEvent.donor_id == donor_id,
            EngagementEvent.status == "rejected",
        )
        .count()
    )
    return {
        "donor_id": donor_id,
        "verified_actions": int(actions or 0),
        "blocked_actions": int(rejected or 0),
        "sponsor_funds_unlocked_myr": round(float(contribution or 0.0), 2),
        "points": int(points or 0),
        "sponsor_pool_remaining_myr": round(sponsor_pool_remaining(db), 2),
    }
