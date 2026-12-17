"""Engine, session factory, dan dependency `get_db`.

`PRAGMA foreign_keys=ON` dieksekusi untuk SETIAP koneksi baru (sifatnya per-connection)
lewat event listener, sehingga integritas FK selalu aktif (architecture §2).
"""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from backend.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False},  # SQLite: dipakai lintas thread (FastAPI/Streamlit)
    future=True,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """Dependency FastAPI: yield session, selalu ditutup di finally."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
