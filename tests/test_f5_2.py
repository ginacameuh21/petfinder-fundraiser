"""F5-2 AppTest verification — Upload Pet + Dashboard pages."""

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


def test_upload_page_loads():
    at = AppTest.from_file(
        os.path.join(_FRONTEND, "pages", "1_Upload_Pet.py"), default_timeout=30
    )
    at.run()
    assert not at.exception
    # Form elements exist
    assert len(at.text_input) >= 2


def test_dashboard_page_loads():
    at = AppTest.from_file(
        os.path.join(_FRONTEND, "pages", "6_Dashboard.py"), default_timeout=30
    )
    at.run()
    assert not at.exception
