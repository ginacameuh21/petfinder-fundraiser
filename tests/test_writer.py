"""Tests untuk AI Profile/Poster Writer (WS2) — preview gratis + unlock premium."""

import uuid

_STORY = (
    "Milo was rescued from a drain near the market and is now safe at the shelter. "
    "He is gentle, loves head scratches, and needs dental care before adoption."
)


def _make_donor(client) -> int:
    email = f"writer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        "/api/donors",
        json={"name": "Writer Tester", "email": email, "password": "secret123"},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


_PET_FORM = {
    "name": "Milo",
    "species": "cat",
    "story": _STORY,
    "shelter_name": "Happy Tails Shelter",
    "medical_condition": "injured",
    "days_in_shelter": "30",
    "tone": "warm",
}


def test_writer_preview_free(client):
    r = client.post("/api/writer/preview", data=_PET_FORM)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["headline"]
    assert body["locked"] is True
    assert body["price_myr"] == 2.0
    assert isinstance(body["hashtags"], list) and body["hashtags"]
    assert body["teaser"]


def test_writer_preview_missing_name(client):
    data = dict(_PET_FORM)
    data["name"] = ""
    r = client.post("/api/writer/preview", data=data)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "MISSING_NAME"


def test_writer_generate_creates_unlock_and_poster(client):
    donor_id = _make_donor(client)
    r = client.post("/api/writer/generate", data={**_PET_FORM, "donor_id": str(donor_id)})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["amount_myr"] == 2.0
    assert body["already_unlocked"] is False
    assert body["description"]
    assert body["social_post"]
    assert body["poster_url"].startswith("/static/uploads/poster_")

    poster = client.get(body["poster_url"])
    assert poster.status_code == 200
    assert poster.headers["content-type"] == "image/png"
    assert poster.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_writer_generate_idempotent(client):
    donor_id = _make_donor(client)
    data = {**_PET_FORM, "donor_id": str(donor_id)}

    first = client.post("/api/writer/generate", data=data)
    assert first.status_code == 200
    assert first.json()["amount_myr"] == 2.0
    assert first.json()["already_unlocked"] is False

    second = client.post("/api/writer/generate", data=data)
    assert second.status_code == 200
    assert second.json()["already_unlocked"] is True
    assert second.json()["amount_myr"] == 0.0
    assert second.json()["receipt_id"] == first.json()["receipt_id"]


def test_writer_generate_unknown_donor(client):
    r = client.post("/api/writer/generate", data={**_PET_FORM, "donor_id": "999999"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "DONOR_NOT_FOUND"


def test_writer_preview_catalog_pet(client):
    pets = client.get("/api/pets", params={"limit": 1}).json()["items"]
    if not pets:
        return  # tidak ada hewan di DB — lewati (lingkungan kosong)
    pet_id = pets[0]["id"]
    r = client.post("/api/writer/preview", data={"pet_id": str(pet_id)})
    assert r.status_code == 200, r.text
    assert r.json()["headline"]
