import asyncio

from app import db, settings
from app.config import Config
from app.tui import MusicApp


def seeded(db_path):
    settings.save_settings({"setup_done": True})
    cfg = Config(lastfm_api_key=None, database_path=db_path)
    with db.connection(db_path) as conn:
        db.replace_library(conn, [
            {"artist": "Radiohead", "tracks": 3, "albums": ["OK Computer"], "genres": ["Rock"]},
            {"artist": "Portishead", "tracks": 2, "albums": ["Dummy"], "genres": []},
        ])
        db.save_recommendations(conn, [
            {"key": "burial", "name": "Burial", "score": 1.0, "reasons": ["Radiohead"]},
            {"key": "massive attack", "name": "Massive Attack", "score": 0.5, "reasons": ["Portishead"]},
        ])
    return cfg


def test_playlist_is_created_shown_and_exported(db_path, tmp_path):
    cfg = seeded(db_path)
    out = tmp_path / "mix.csv"

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            app.query_one("#pl-name").value = "Mix"
            app.query_one("#pl-create").press()
            await pilot.pause()
            assert app.query_one("#pl-table").row_count == 1
            app.query_one("#pl-table").move_cursor(row=0)
            app.query_one("#pl-show").press()
            await pilot.pause()
            assert app.query_one("#pl-items").row_count == 2
            app.query_one("#pl-format").value = "csv"
            app.query_one("#pl-output").value = str(out)
            app.query_one("#pl-export").press()
            await pilot.pause()

    asyncio.run(scenario())
    assert out.read_text(encoding="utf-8").startswith("position,artist")


def test_library_filter_and_recommendation_views(db_path):
    cfg = seeded(db_path)

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            app.query_one("#lib-filter").value = "radio"
            await pilot.pause()
            assert app.query_one("#library-table").row_count == 1
            app.action_cycle_view()  # new -> liked
            await pilot.pause()
            assert app.query_one("#recs-table").row_count == 0
            app.action_cycle_view()
            app.action_cycle_view()  # -> new again
            await pilot.pause()
            assert app.query_one("#recs-table").row_count == 2

    asyncio.run(scenario())


def test_hiding_and_undo_work_from_the_keyboard(db_path):
    cfg = seeded(db_path)

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            app.query_one("#recs-table").move_cursor(row=0)
            await pilot.press("d")
            await pilot.pause()
            assert app.query_one("#recs-table").row_count == 1
            app.action_cycle_view()
            app.action_cycle_view()  # dismissed view
            await pilot.pause()
            assert app.query_one("#recs-table").row_count == 1
            await pilot.press("u")  # undo moves it back to new
            await pilot.pause()

    asyncio.run(scenario())
    with db.connection(db_path) as conn:
        assert [r["name"] for r in db.list_recommendations(conn, "new")] == ["Burial", "Massive Attack"]


def test_web_app_can_be_started_and_stopped_from_the_terminal(db_path):
    cfg = seeded(db_path)

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            app.query_one("#web-port").value = "0"  # any free port
            app.query_one("#web-toggle").press()
            await pilot.pause()
            assert app._server is not None
            app.query_one("#web-toggle").press()
            await pilot.pause()
            assert app._server is None

    asyncio.run(scenario())
