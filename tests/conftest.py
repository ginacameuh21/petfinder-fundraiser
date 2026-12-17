"""Pytest configuration + shared fixtures."""

from pathlib import Path

import pytest

from backend.services.scoring import ScoringService


@pytest.fixture(scope="session")
def scoring_service():
    """Muat model sekali per sesi test — hindari reload berulang (O2)."""
    return ScoringService.load(Path("models"))
