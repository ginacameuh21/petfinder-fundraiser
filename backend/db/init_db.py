"""Inisialisasi database PawFund.

Membuat seluruh tabel dari metadata model, serta memastikan PRAGMA
(`foreign_keys=ON`, `journal_mode=WAL`) aktif.

Jalankan sebagai script:
    python -m backend.db.init_db
"""

from __future__ import annotations

from pathlib import Path

from backend.config import settings
from backend.db.models import Base
from backend.db.session import engine


def db_path() -> str:
    """Ambil path file dari DATABASE_URL (mis. `sqlite:///data/pawfund.db`)."""
    url = settings.DATABASE_URL
    return url.split("sqlite:///")[-1] if url.startswith("sqlite") else url


def init_db() -> None:
    Path(db_path()).parent.mkdir(parents=True, exist_ok=True)

    Base.metadata.create_all(bind=engine)

    # AUTOCOMMIT agar PRAGMA journal_mode dapat diubah (tidak boleh di dalam transaksi).
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.exec_driver_sql("PRAGMA journal_mode=WAL")
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")

    print(f"Database initialized at {db_path()}")


if __name__ == "__main__":
    init_db()
