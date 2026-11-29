import pytest

from app import db, service
from app.config import Config


def make_cfg(**overrides):
    base = dict(lastfm_api_key="test", database_path=":memory:", top_n=50, cache_days=30)
    base.update(overrides)
    return Config(**base)


def test_refresh_ranks_and_skips_library(db_path, profile, fake_lastfm):
    cfg = make_cfg(database_path=db_path)
    with db.connection(db_path) as conn:
        db.replace_library(conn, profile)
        result = service.refresh(conn, fake_lastfm, cfg)
        recs = db.list_recommendations(conn, "new")

    names = [r["name"] for r in recs]
    assert "Thom Yorke" in names and "Massive Attack" in names
    assert "Radiohead" not in names and "Muse" not in names  # already in library
    assert recs[0]["name"] in ("Muse", "Thom Yorke")  # Muse is suggested by two artists
    assert result["new"] == len(recs)


def test_second_refresh_uses_cache(db_path, profile, fake_lastfm):
    cfg = make_cfg(database_path=db_path)
    with db.connection(db_path) as conn:
        db.replace_library(conn, profile)
        service.refresh(conn, fake_lastfm, cfg)
        first_calls = len(fake_lastfm.calls)
        service.refresh(conn, fake_lastfm, cfg)
    assert first_calls == 3
    assert len(fake_lastfm.calls) == first_calls  # no new API calls


def test_dismissed_stays_gone_and_liked_survives_refresh(db_path, profile, fake_lastfm):
    cfg = make_cfg(database_path=db_path)
    with db.connection(db_path) as conn:
        db.replace_library(conn, profile)
        service.refresh(conn, fake_lastfm, cfg)
        recs = {r["name"]: r["id"] for r in db.list_recommendations(conn, "new")}
        db.set_status(conn, recs["Thom Yorke"], "dismissed")
        db.set_status(conn, recs["Massive Attack"], "liked")
        service.refresh(conn, fake_lastfm, cfg)

        assert "Thom Yorke" not in [r["name"] for r in db.list_recommendations(conn, "new")]
        liked = db.list_recommendations(conn, "liked")
        assert [r["name"] for r in liked] == ["Massive Attack"]


def test_liked_artist_is_used_as_extra_source(db_path, profile, fake_lastfm):
    cfg = make_cfg(database_path=db_path)
    with db.connection(db_path) as conn:
        db.replace_library(conn, profile)
        service.refresh(conn, fake_lastfm, cfg)
        rec = next(r for r in db.list_recommendations(conn, "new") if r["name"] == "Massive Attack")
        db.set_status(conn, rec["id"], "liked")
        fake_lastfm.calls.clear()
        fake_lastfm.similar["Massive Attack"] = [{"name": "Burial", "match": 0.9}]
        service.refresh(conn, fake_lastfm, cfg)
        names = [r["name"] for r in db.list_recommendations(conn, "new")]
    assert "Burial" in names
    assert fake_lastfm.calls == ["Massive Attack"]  # only the new source is queried


def test_refresh_without_key_or_library_is_a_service_error(db_path, profile):
    cfg = make_cfg(database_path=db_path)
    with db.connection(db_path) as conn:
        with pytest.raises(service.ServiceError):
            service.refresh(conn, None, cfg)
        with pytest.raises(service.ServiceError):
            service.refresh(conn, object(), cfg)  # empty library


def test_parse_profile_rejects_bad_shapes():
    assert service.parse_profile([{"artist": "A", "tracks": 1}])
    with pytest.raises(ValueError):
        service.parse_profile({"artist": "A"})
    with pytest.raises(ValueError):
        service.parse_profile([{"tracks": 1}])
    with pytest.raises(ValueError):
        service.parse_profile([{"artist": "A", "tracks": "many"}])
