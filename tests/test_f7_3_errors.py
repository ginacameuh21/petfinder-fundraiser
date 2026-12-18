"""F7-3 tests — error schema uniformity across all error codes."""

import uuid

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(scope="module")
def client(scoring_service):
    with TestClient(app) as c:
        yield c


def _assert_error_schema(response, expected_code):
    """All errors must match: {error: {code, message, details}}."""
    data = response.json()
    assert "error" in data, f"Missing 'error' key: {data}"
    assert "code" in data["error"], f"Missing error.code: {data}"
    assert "message" in data["error"], f"Missing error.message: {data}"
    assert data["error"]["code"] == expected_code, (
        f"Expected code {expected_code}, got {data['error']['code']}"
    )


def test_error_404_pet(client):
    r = client.get("/api/pets/999999")
    assert r.status_code == 404
    _assert_error_schema(r, "PET_NOT_FOUND")


def test_error_404_donor(client):
    r = client.get("/api/donors/999999")
    assert r.status_code == 404
    _assert_error_schema(r, "DONOR_NOT_FOUND")


def test_error_404_donation(client):
    r = client.get("/api/donations/999999")
    assert r.status_code == 404
    _assert_error_schema(r, "DONATION_NOT_FOUND")


def test_error_422_validation(client):
    r = client.post("/api/donors", json={"name": "X"})  # missing email
    assert r.status_code == 422
    _assert_error_schema(r, "VALIDATION_ERROR")


def test_error_409_duplicate_email(client):
    email = f"dup_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/donors", json={"name": "Dup", "email": email})
    r = client.post("/api/donors", json={"name": "Dup2", "email": email})
    assert r.status_code == 409
    _assert_error_schema(r, "EMAIL_ALREADY_EXISTS")
