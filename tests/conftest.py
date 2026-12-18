"""Pytest configuration + shared fixtures."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import app, limiter
from backend.services import safeguards
from backend.services.scoring import ScoringService


@pytest.fixture(scope="session")
def scoring_service():
    """Muat model sekali per sesi test — hindari reload berulang (O2)."""
    return ScoringService.load(Path("models"))


@pytest.fixture(scope="session")
def client():
    """TestClient dengan lifespan aktif.

    IMPORTANT: TestClient HARUS dipakai sebagai context manager
    (`with TestClient(app) as c:`) agar FastAPI lifespan berjalan dan
    ScoringService termuat. Tanpa itu, model tidak dimuat dan scoring E-02
    akan gagal secara diam-diam.
    """
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset_safeguards_state():
    """Reset state safeguards (rate-limit + IP block + donor velocity) tiap test.

    State ini in-memory & global; tanpa reset, test menjadi order-dependent
    (test berikutnya bisa kena limit/block dari test sebelumnya — F7-1).
    """
    safeguards.reset_state()
    limiter.reset()
    yield
    safeguards.reset_state()
    limiter.reset()
