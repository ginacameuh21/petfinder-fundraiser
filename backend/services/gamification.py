"""Gamifikasi donatur — poin, bintang, dan papan peringkat.

Semua nilai DITURUNKAN dari riwayat donasi (tanpa tabel/kolom baru). Hanya donasi
berstatus "terhitung" yang dihitung — memakai `ledger.final_statuses()`
(released saat ESCROW_MODE aktif, else confirmed) — sehingga donasi yang
di-refund tidak pernah menambah poin.
"""

from __future__ import annotations

import math

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.db.models import Donation, Donor, EngagementEvent
from backend.services.engagement import engagement_points
from backend.services.ledger import final_statuses

# Poin = apresiasi frekuensi + nominal. Donasi mikro (RM 1–5) → keduanya penting.
POINTS_PER_DONATION = 10
POINTS_PER_MYR = 5

MAX_STARS = 5

# Ambang bintang, berurut naik berdasarkan min_points.
STAR_TIERS: list[dict] = [
    {"stars": 1, "min_points": 0, "label": "Newcomer"},
    {"stars": 2, "min_points": 50, "label": "Helper"},
    {"stars": 3, "min_points": 150, "label": "Champion"},
    {"stars": 4, "min_points": 350, "label": "Hero"},
    {"stars": 5, "min_points": 700, "label": "Legend"},
]


def compute_points(donation_count: int, total_myr: float) -> int:
    """Rumus poin: `10/donasi + 5/RM` (nominal MYR dibulatkan ke bawah)."""
    return POINTS_PER_DONATION * int(donation_count) + POINTS_PER_MYR * int(
        math.floor(float(total_myr))
    )


def _tier_for(points: int) -> dict:
    tier = STAR_TIERS[0]
    for candidate in STAR_TIERS:
        if points >= candidate["min_points"]:
            tier = candidate
        else:
            break
    return tier


def _next_tier(stars: int) -> dict | None:
    for candidate in STAR_TIERS:
        if candidate["stars"] == stars + 1:
            return candidate
    return None


def _counted_totals(db: Session, donor_id: int) -> tuple[int, float]:
    """(jumlah donasi terhitung, total MYR terhitung) untuk satu donatur."""
    statuses = final_statuses()
    count, total = (
        db.query(
            func.count(Donation.id),
            func.coalesce(func.sum(Donation.amount), 0.0),
        )
        .filter(Donation.donor_id == donor_id, Donation.status.in_(statuses))
        .one()
    )
    return int(count or 0), float(total or 0.0)


def donor_gamification(db: Session, donor_id: int) -> dict:
    """Ringkasan poin + bintang + progres untuk satu donatur.

    Total poin = poin donasi (10/donasi + 5/RM) + poin aksi komunitas terverifikasi.
    """
    count, total = _counted_totals(db, donor_id)
    return _summarize(count, total, engagement_points(db, donor_id))


def _summarize(count: int, total: float, engagement_pts: int = 0) -> dict:
    donation_points = compute_points(count, total)
    engagement_pts = int(engagement_pts or 0)
    points = donation_points + engagement_pts
    tier = _tier_for(points)
    nxt = _next_tier(tier["stars"])

    summary = {
        "points": points,
        "donation_points": donation_points,
        "engagement_points": engagement_pts,
        "stars": tier["stars"],
        "level_label": tier["label"],
        "counted_donations": count,
        "counted_total_myr": round(total, 2),
        "next_stars": None,
        "next_level_label": None,
        "next_star_points": None,
        "star_progress": 1.0,
    }
    if nxt is not None:
        span = nxt["min_points"] - tier["min_points"]
        summary["next_stars"] = nxt["stars"]
        summary["next_level_label"] = nxt["label"]
        summary["next_star_points"] = nxt["min_points"]
        summary["star_progress"] = (
            min(1.0, max(0.0, (points - tier["min_points"]) / span))
            if span > 0
            else 1.0
        )
    return summary


def leaderboard(db: Session, limit: int = 10) -> list[dict]:
    """Peringkat donatur berdasarkan poin (donasi terhitung + aksi komunitas)."""
    statuses = final_statuses()

    donation_rows = (
        db.query(
            Donation.donor_id,
            func.count(Donation.id),
            func.coalesce(func.sum(Donation.amount), 0.0),
        )
        .filter(Donation.status.in_(statuses))
        .group_by(Donation.donor_id)
        .all()
    )
    donations_by_donor = {
        int(donor_id): (int(count or 0), float(total or 0.0))
        for donor_id, count, total in donation_rows
    }

    engagement_rows = (
        db.query(
            EngagementEvent.donor_id,
            func.coalesce(func.sum(EngagementEvent.points), 0),
        )
        .filter(EngagementEvent.status == "credited")
        .group_by(EngagementEvent.donor_id)
        .all()
    )
    engagement_by_donor = {
        int(donor_id): int(pts or 0) for donor_id, pts in engagement_rows
    }

    donor_ids = set(donations_by_donor) | set(engagement_by_donor)
    if not donor_ids:
        return []

    names = dict(db.query(Donor.id, Donor.name).filter(Donor.id.in_(donor_ids)).all())

    entries: list[dict] = []
    for donor_id in donor_ids:
        count, total = donations_by_donor.get(donor_id, (0, 0.0))
        summary = _summarize(count, total, engagement_by_donor.get(donor_id, 0))
        entries.append(
            {
                "donor_id": donor_id,
                "name": names.get(donor_id),
                "points": summary["points"],
                "engagement_points": summary["engagement_points"],
                "stars": summary["stars"],
                "level_label": summary["level_label"],
                "counted_donations": summary["counted_donations"],
                "counted_total_myr": summary["counted_total_myr"],
            }
        )

    entries.sort(key=lambda e: (-e["points"], e["donor_id"]))
    return entries[:limit]
