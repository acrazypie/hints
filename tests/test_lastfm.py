import requests

from app.lastfm import LastFMClient


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class FakeSession:
    def __init__(self, response=None, exc=None):
        self.response = response
        self.exc = exc
        self.params = None

    def get(self, url, params=None, timeout=None):
        self.params = params
        if self.exc:
            raise self.exc
        return self.response


def client(session):
    return LastFMClient("KEY", session=session, min_interval=0)


def test_parses_similar_artists_and_clamps_match():
    session = FakeSession(
        FakeResponse(
            {
                "similarartists": {
                    "artist": [
                        {"name": "Muse", "match": "0.75"},
                        {"name": "Bad", "match": "x"},
                        {"name": "Over", "match": 3},
                    ]
                }
            }
        )
    )
    result = client(session).similar_artists("Radiohead", limit=10)
    assert result == [
        {"name": "Muse", "match": 0.75},
        {"name": "Bad", "match": 0.0},
        {"name": "Over", "match": 1.0},
    ]
    assert session.params["method"] == "artist.getsimilar"
    assert session.params["autocorrect"] == 1
    assert session.params["limit"] == 10


def test_unknown_artist_is_an_empty_answer_not_an_error():
    session = FakeSession(FakeResponse({"error": 6, "message": "Artist not found"}))
    assert client(session).similar_artists("Nobody") == []


def test_other_api_errors_return_none_so_nothing_is_cached():
    session = FakeSession(FakeResponse({"error": 10, "message": "Invalid API key"}))
    assert client(session).similar_artists("Radiohead") is None


def test_network_error_returns_none_and_does_not_leak_the_key(caplog):
    session = FakeSession(exc=requests.ConnectionError("https://x?api_key=SECRET"))
    with caplog.at_level("WARNING"):
        assert client(session).similar_artists("Radiohead") is None
    assert "SECRET" not in caplog.text


def test_rate_limit_response_returns_none():
    session = FakeSession(FakeResponse({}, status=429))
    assert client(session).similar_artists("Radiohead") is None
