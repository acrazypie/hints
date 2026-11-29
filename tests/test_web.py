import io
import json

import pytest

from app import create_app
from app.config import Config


@pytest.fixture
def make_client(db_path, fake_lastfm):
    def _make(lastfm=fake_lastfm, key="test"):
        cfg = Config(lastfm_api_key=key, database_path=db_path)
        app = create_app(cfg, lastfm_client=lastfm)
        app.config["TESTING"] = True
        return app.test_client()

    return _make


def test_upload_refresh_feedback_and_persistence(make_client, profile, db_path):
    client = make_client()

    body = json.dumps(profile).encode()
    res = client.post(
        "/api/profile",
        data={"file": (io.BytesIO(body), "profile.json")},
        content_type="multipart/form-data",
    )
    assert res.status_code == 200
    assert res.get_json() == {"artists": 3, "tracks": 57}

    res = client.post("/api/recommendations/refresh")
    assert res.status_code == 200, res.get_json()
    recs = client.get("/api/recommendations").get_json()
    assert recs and all(r["status"] == "new" for r in recs)
    assert all(r["reasons"] for r in recs)

    first = recs[0]["id"]
    assert client.post(f"/api/recommendations/{first}/like").get_json()["status"] == "liked"
    second = recs[1]["id"]
    assert client.post(f"/api/recommendations/{second}/dismiss").status_code == 200
    assert client.post("/api/recommendations/9999/like").status_code == 404

    # Feedback survives a restart: a new app on the same database file.
    restarted = make_client().get("/api/recommendations").get_json()
    assert first not in [r["id"] for r in restarted]
    assert second not in [r["id"] for r in restarted]


def test_refresh_without_key_returns_clear_error(make_client, profile):
    client = make_client(lastfm=None, key=None)
    client.post("/api/profile", json=profile)
    res = client.post("/api/recommendations/refresh")
    assert res.status_code == 400
    assert "LASTFM_API_KEY" in res.get_json()["error"]


def test_invalid_profile_is_rejected(make_client):
    client = make_client()
    res = client.post("/api/profile", json={"not": "a list"})
    assert res.status_code == 400


def test_html_pages_render(make_client, profile):
    client = make_client()
    client.post("/api/profile", json=profile)
    client.post("/api/recommendations/refresh")
    page = client.get("/")
    assert page.status_code == 200
    assert b"because you have" in page.data
    assert client.get("/upload").status_code == 200
