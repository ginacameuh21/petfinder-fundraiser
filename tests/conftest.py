"""Pytest configuration + shared fixtures."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import app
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
