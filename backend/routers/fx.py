"""FX (kurs mata uang) endpoint — daftar mata uang & kurs MYR terkini.

Dipakai halaman Donate untuk mengisi pilihan mata uang dan menampilkan
perkiraan nominal RM sebelum donasi dikirim.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter

from backend.services.fx import FX_SOURCE_NAME, get_rates

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/fx", tags=["fx"])


@router.get("/rates")
def fx_rates() -> dict:
    """Kurs terkini: `currencies[CODE]` = MYR per 1 unit mata uang tersebut."""
    rates = get_rates()
    return {
        "base": "MYR",
        "source": FX_SOURCE_NAME if rates["live"] else "fallback",
        "is_live": bool(rates["live"]),
        "fetched_at": rates["fetched_at"],
        "currencies": rates["myr_per_unit"],
    }
