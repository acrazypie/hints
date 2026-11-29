import asyncio

import pytest

import hints
from app import db, service, settings
from app.config import Config
from app.tui import MusicApp


def with_recs(db_path):
    settings.save_settings({"setup_done": True})
    with db.connection(db_path) as conn:
        db.save_recommendations(conn, [
            {"key": "burial", "name": "Burial", "score": 1.0, "reasons": ["Radiohead"]},
            {"key": "massive attack", "name": "Massive Attack", "score": 0.5, "reasons": ["Portishead"]},
        ])
        ids = {r["name"]: r["id"] for r in db.list_recommendations(conn, "new")}
        db.set_status(conn, ids["Burial"], "liked")


def test_liked_only_playlist_contains_just_the_liked_artists(db_path):
    with_recs(db_path)
    with db.connection(db_path) as conn:
        service.create_recommended_playlist(conn, "Loved", source="liked")
        items = db.get_playlist(conn, "Loved")["items"]
    assert [i["name"] for i in items] == ["Burial"]


def test_liked_playlist_needs_liked_artists(db_path):
    settings.save_settings({"setup_done": True})
    with db.connection(db_path) as conn:
        with pytest.raises(service.ServiceError, match="not liked any"):
            service.create_recommended_playlist(conn, "Empty", source="liked")


def test_unknown_source_is_rejected(db_path):
    with db.connection(db_path) as conn:
        with pytest.raises(service.ServiceError):
            service.create_recommended_playlist(conn, "X", source="everything")


def test_remove_deletes_the_playlist_and_its_items(db_path):
    with_recs(db_path)
    with db.connection(db_path) as conn:
        service.create_recommended_playlist(conn, "Gone")
        service.remove_playlist(conn, "Gone")
        assert db.get_playlist(conn, "Gone") is None
        assert conn.execute("SELECT COUNT(*) FROM playlist_item").fetchone()[0] == 0
        with pytest.raises(service.ServiceError):
            service.remove_playlist(conn, "Gone")


def test_cli_create_liked_and_remove_with_yes(db_path, capsys):
    with_recs(db_path)
    assert hints.main(["--db", db_path, "playlist", "create", "Loved", "--from", "liked"]) == 0
    assert "1 liked artists" in capsys.readouterr().out
    assert hints.main(["--db", db_path, "playlist", "remove", "Loved", "--yes"]) == 0
    assert hints.main(["--db", db_path, "playlist", "list"]) == 0


def test_cli_remove_refuses_without_a_terminal_or_yes(db_path, capsys):
    with_recs(db_path)
    hints.main(["--db", db_path, "playlist", "create", "Keep"])
    assert hints.main(["--db", db_path, "playlist", "remove", "Keep"]) == 1
    with db.connection(db_path) as conn:
        assert db.get_playlist(conn, "Keep") is not None


def test_terminal_app_creates_liked_playlist_and_removes_after_confirming(db_path):
    with_recs(db_path)
    cfg = Config(lastfm_api_key=None, database_path=db_path)

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            app.query_one("#pl-name").value = "Loved"
            app.query_one("#pl-create-liked").press()
            await pilot.pause()
            assert app.query_one("#pl-table").row_count == 1
            app.query_one("#pl-table").move_cursor(row=0)
            app.query_one("#pl-remove").press()
            await pilot.pause()
            app.screen.query_one("#confirm-yes").press()
            await pilot.pause()
            assert app.query_one("#pl-table").row_count == 0

    asyncio.run(scenario())
    with db.connection(db_path) as conn:
        assert db.get_playlist(conn, "Loved") is None


def test_terminal_app_keeps_the_playlist_if_you_say_no(db_path):
    with_recs(db_path)
    cfg = Config(lastfm_api_key=None, database_path=db_path)

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            app.query_one("#pl-name").value = "Keep"
            app.query_one("#pl-create").press()
            await pilot.pause()
            app.query_one("#pl-table").move_cursor(row=0)
            app.query_one("#pl-remove").press()
            await pilot.pause()
            app.screen.query_one("#confirm-no").press()
            await pilot.pause()
            assert app.query_one("#pl-table").row_count == 1

    asyncio.run(scenario())
