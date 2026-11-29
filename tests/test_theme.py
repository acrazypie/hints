import asyncio

from app import settings
from app.config import Config
from app.tui import MusicApp


def test_theme_choice_is_saved_and_restored(db_path):
    cfg = Config(lastfm_api_key=None, database_path=db_path)
    settings.save_settings({"setup_done": True})

    async def change():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            app.theme = "nord"
            await pilot.pause()

    asyncio.run(change())
    assert settings.load_settings()["theme"] == "nord"

    async def restart():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            assert app.theme == "nord"

    asyncio.run(restart())


def test_unknown_saved_theme_is_ignored(db_path):
    settings.save_settings({"setup_done": True, "theme": "no-such-theme"})
    cfg = Config(lastfm_api_key=None, database_path=db_path)

    async def start():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            assert app.theme != "no-such-theme"

    asyncio.run(start())
