"""Layanan kurs mata uang (FX) untuk donasi multi-mata-uang.

Sumber kurs: open.er-api.com (tanpa API key). Semua nilai dinormalkan menjadi
**MYR per 1 unit mata uang asing** agar pemakaian di UI cukup mengalikan.

Kurs diambil pada saat donasi dibuat (dengan cache pendek ``CACHE_TTL_SECONDS``)
sehingga nominal RM yang tersimpan memakai kurs yang berlaku saat donasi itu
dilakukan. Bila jaringan gagal, dipakai kurs terakhir yang berhasil diambil;
bila belum ada sama sekali, dipakai tabel fallback statis (ditandai
``is_live=False`` agar UI dapat memberi tahu pengguna).
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException

logger = logging.getLogger(__name__)

FX_SOURCE_URL = "https://open.er-api.com/v6/latest/MYR"
FX_SOURCE_NAME = "open.er-api.com"
CACHE_TTL_SECONDS = 300  # kurs dianggap masih berlaku selama 5 menit
_HTTP_TIMEOUT = 10.0

# Fallback statis — HANYA dipakai bila jaringan gagal dan belum ada kurs live.
# Nilai perkiraan (MYR per 1 unit), bukan kurs resmi.
_FALLBACK_MYR_PER_UNIT: dict[str, float] = {
    "MYR": 1.0,
    "USD": 4.17,
    "SGD": 3.20,
    "BND": 3.20,
    "EUR": 4.85,
    "GBP": 5.55,
    "AUD": 2.75,
    "NZD": 2.55,
    "CAD": 3.05,
    "CHF": 5.10,
    "JPY": 0.028,
    "CNY": 0.59,
    "HKD": 0.53,
    "TWD": 0.13,
    "KRW": 0.0029,
    "THB": 0.12,
    "PHP": 0.071,
    "IDR": 0.00026,
    "VND": 0.00016,
    "INR": 0.049,
    "AED": 1.14,
    "SAR": 1.11,
    "QAR": 1.14,
    "KWD": 13.60,
    "EGP": 0.084,
    "ZAR": 0.23,
    "TRY": 0.12,
    "BRL": 0.72,
    "MXN": 0.21,
}

# Cache modul-level: {"myr_per_unit": {...}, "fetched_at": str, "live": bool, "ts": float}
_cache: Optional[dict] = None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _fetch_live() -> Optional[dict]:
    """Ambil kurs live dari sumber. Return None bila gagal (tanpa raise)."""
    try:
        with urllib.request.urlopen(FX_SOURCE_URL, timeout=_HTTP_TIMEOUT) as resp:
            payload = json.load(resp)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
        logger.warning("Gagal mengambil kurs live dari %s: %s", FX_SOURCE_NAME, e)
        return None

    rates = payload.get("rates") or {}
    if payload.get("result") != "success" or not rates:
        logger.warning("Respons kurs tidak valid dari %s", FX_SOURCE_NAME)
        return None

    # Sumber memberi "1 MYR = X unit asing" → dibalik menjadi "1 unit asing = X MYR".
    myr_per_unit: dict[str, float] = {"MYR": 1.0}
    for code, per_myr in rates.items():
        try:
            value = float(per_myr)
        except (TypeError, ValueError):
            continue
        if value > 0:
            myr_per_unit[str(code).upper()] = 1.0 / value

    return {
        "myr_per_unit": myr_per_unit,
        "fetched_at": payload.get("time_last_update_utc") or _now_iso(),
        "live": True,
    }


def get_rates(force: bool = False) -> dict:
    """Kurs terkini (dict dengan myr_per_unit, fetched_at, live)."""
    global _cache
    now = time.time()
    if not force and _cache is not None and now - _cache["ts"] < CACHE_TTL_SECONDS:
        return _cache

    fresh = _fetch_live()
    if fresh is not None:
        fresh["ts"] = now
        _cache = fresh
        return _cache

    if _cache is not None:
        # Kurs terakhir yang berhasil — masih lebih baik daripada fallback statis.
        return _cache

    _cache = {
        "myr_per_unit": dict(_FALLBACK_MYR_PER_UNIT),
        "fetched_at": _now_iso(),
        "live": False,
        "ts": now,
    }
    return _cache


def convert_to_myr(amount: float, currency: str = "MYR") -> dict:
    """Konversi `amount` dalam `currency` ke MYR memakai kurs yang berlaku sekarang.

    Raise HTTPException(422 UNSUPPORTED_CURRENCY) bila kode mata uang tak dikenal.
    """
    code = (currency or "MYR").strip().upper()
    rates = get_rates()
    rate = rates["myr_per_unit"].get(code)
    if rate is None:
        raise HTTPException(status_code=422, detail="UNSUPPORTED_CURRENCY")

    amount_myr = round(float(amount) * rate, 2)
    return {
        "original_currency": code,
        "original_amount": round(float(amount), 2),
        "fx_rate": rate,  # MYR per 1 unit `code` saat donasi dibuat
        "amount_myr": amount_myr,
        "rate_is_live": bool(rates["live"]),
        "rate_fetched_at": rates["fetched_at"],
    }
