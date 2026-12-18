"""F5-1 tests — API client unit tests (tanpa UI Streamlit)."""

import pytest

from frontend.api_client import APIError, PawFundClient


# Skip bila backend tidak berjalan
def _backend_up():
    try:
        c = PawFundClient()
        c.health()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _backend_up(), reason="Backend not running at localhost:8000"
)


@pytest.fixture(scope="module")
def client():
    return PawFundClient()


def test_health(client):
    h = client.health()
    assert h["status"] == "ok"
    assert h["db"] == "up"


def test_list_pets(client):
    result = client.list_pets(limit=5)
    assert "items" in result
    assert isinstance(result["items"], list)


def test_get_pet_not_found(client):
    with pytest.raises(APIError) as exc:
        client.get_pet(999999)
    assert exc.value.status_code == 404
    assert exc.value.code == "PET_NOT_FOUND"
