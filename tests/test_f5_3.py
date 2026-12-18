"""F5-3 AppTest verification — Catalog + Recommendations pages."""

import os
import sys

import pytest

_FRONTEND = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
if _FRONTEND not in sys.path:
    sys.path.insert(0, _FRONTEND)

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


def _backend_up():
    try:
        from frontend.api_client import PawFundClient

        PawFundClient().health()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _backend_up(), reason="Backend not running at localhost:8000"
)


def test_catalog_page_loads():
    at = AppTest.from_file(
        os.path.join(_FRONTEND, "pages", "2_Catalog.py"), default_timeout=30
    )
    at.run()
    assert not at.exception
    # Filter widgets exist
    assert len(at.selectbox) >= 2


def test_recommendations_page_loads():
    at = AppTest.from_file(
        os.path.join(_FRONTEND, "pages", "4_Recommendations.py"), default_timeout=30
    )
    at.run()
    # Without donor_id, should show info message (no crash)
    assert not at.exception
