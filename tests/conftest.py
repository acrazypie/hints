import pytest


class FakeLastFM:
    """Stands in for LastFMClient. similar maps artist name -> list of {name, match}."""

    def __init__(self, similar):
        self.similar = similar
        self.calls = []

    def similar_artists(self, artist, limit=30):
        self.calls.append(artist)
        return self.similar.get(artist, [])


@pytest.fixture
def fake_lastfm():
    return FakeLastFM(
        {
            "Radiohead": [{"name": "Thom Yorke", "match": 0.9}, {"name": "Muse", "match": 0.6}],
            "Portishead": [{"name": "Massive Attack", "match": 0.8}, {"name": "Muse", "match": 0.4}],
            "Muse": [{"name": "Radiohead", "match": 0.7}],
        }
    )


@pytest.fixture
def profile():
    return [
        {"artist": "Radiohead", "tracks": 40, "albums": ["OK Computer"], "genres": ["Rock"]},
        {"artist": "Portishead", "tracks": 12, "albums": ["Dummy"], "genres": ["Trip Hop"]},
        {"artist": "Muse", "tracks": 5, "albums": [], "genres": []},
    ]


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Tests never read the user's saved settings, environment or project .env."""
    monkeypatch.setenv("HINTS_SETTINGS", str(tmp_path / "settings.json"))
    monkeypatch.delenv("LASTFM_API_KEY", raising=False)
    monkeypatch.delenv("DATABASE_PATH", raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")
