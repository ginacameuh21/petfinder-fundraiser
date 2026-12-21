"""Safeguards — fraud heuristics + logging utilities (architecture §9.3).

Semua state disimpan in-memory + thread-safe. Untuk produksi nyata ini harus
diganti dengan Redis, tetapi memadai untuk skala demo/hackathon.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from threading import Lock

from sqlalchemy.orm import Session

from backend.db.models import Donation

logger = logging.getLogger(__name__)

# In-memory rate tracking untuk IP block (thread-safe)
_ip_requests: dict[str, list[datetime]] = defaultdict(list)  # ip → [timestamps]
_ip_blocked_until: dict[str, datetime] = {}  # ip → datetime
_ip_lock = Lock()

# In-memory donor velocity tracking
_donor_donations: dict[int, list[datetime]] = defaultdict(list)  # donor_id → [timestamps]
_donor_lock = Lock()

# Constants (architecture §9.3)
# Dinaikkan 20 → 60 req/min agar judge browsing (catalog + beberapa pet + donasi)
# tidak kena blok; 60/min masih efektif menahan burst bot (1 req/detik sustained).
IP_BLOCK_THRESHOLD = 60  # requests per minute
IP_BLOCK_DURATION_MIN = 5
DONOR_VELOCITY_THRESHOLD = 5  # donations per hour
DONOR_VELOCITY_WINDOW_HOURS = 1


def check_ip_block(ip: str) -> bool:
    """Return True bila IP sedang diblokir."""
    with _ip_lock:
        blocked_until = _ip_blocked_until.get(ip)
        if blocked_until and datetime.now(timezone.utc) < blocked_until:
            return True
        # Bersihkan entri kedaluwarsa
        if blocked_until:
            del _ip_blocked_until[ip]
        return False


def record_ip_request(ip: str) -> bool:
    """Catat request; bila melewati threshold → blokir IP. Return True bila baru diblokir."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=1)

    with _ip_lock:
        _ip_requests[ip] = [t for t in _ip_requests[ip] if t > cutoff]
        _ip_requests[ip].append(now)

        if len(_ip_requests[ip]) > IP_BLOCK_THRESHOLD:
            _ip_blocked_until[ip] = now + timedelta(minutes=IP_BLOCK_DURATION_MIN)
            logger.warning(
                "IP %s blocked for %smin (exceeded %s req/min)",
                ip,
                IP_BLOCK_DURATION_MIN,
                IP_BLOCK_THRESHOLD,
            )
            return True
    return False


def record_donor_donation(donor_id: int) -> bool:
    """Catat donasi; bila velocity melewati threshold → flag. Return True bila flagged."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=DONOR_VELOCITY_WINDOW_HOURS)

    with _donor_lock:
        _donor_donations[donor_id] = [
            t for t in _donor_donations[donor_id] if t > cutoff
        ]
        _donor_donations[donor_id].append(now)

        if len(_donor_donations[donor_id]) > DONOR_VELOCITY_THRESHOLD:
            logger.warning(
                "Donor %s velocity flag: %s donations in last %sh",
                donor_id,
                len(_donor_donations[donor_id]),
                DONOR_VELOCITY_WINDOW_HOURS,
            )
            return True
    return False


def is_donor_flagged(db: Session, donor_id: int) -> bool:
    """Persistent check: apakah donor ini baru-baru ini melewati threshold?"""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=DONOR_VELOCITY_WINDOW_HOURS)
    count = (
        db.query(Donation)
        .filter(
            Donation.donor_id == donor_id,
            Donation.created_at >= cutoff.isoformat(),
        )
        .count()
    )
    return count > DONOR_VELOCITY_THRESHOLD


def reset_state() -> None:
    """Untuk testing — reset seluruh state in-memory."""
    with _ip_lock:
        _ip_requests.clear()
        _ip_blocked_until.clear()
    with _donor_lock:
        _donor_donations.clear()
