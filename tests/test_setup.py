import asyncio
import json

from app import settings
from app.config import Config, load_config
from app.tui import MusicApp, SetupScreen

GOOD_KEY = "0123456789abcdef0123456789abcdef"


def test_validation_catches_missing_folders_and_bad_keys(tmp_path):
    assert settings.validate_setup(str(tmp_path), GOOD_KEY) == []
    assert settings.validate_setup("", "") == []  # both optional for now
    assert any("does not exist" in p for p in settings.validate_setup(str(tmp_path / "nope"), ""))
    assert any("32" in p for p in settings.validate_setup("", "not-a-key"))


def test_settings_are_saved_private_and_merged(tmp_path):
    path = settings.save_settings({"music_folder": str(tmp_path), "lastfm_api_key": GOOD_KEY})
    settings.save_settings({"setup_done": True})
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == {"music_folder": str(tmp_path), "lastfm_api_key": GOOD_KEY, "setup_done": True}
    assert (path.stat().st_mode & 0o777) == 0o600


def test_config_precedence_env_then_saved_then_default(tmp_path, monkeypatch):
    settings.save_settings({"lastfm_api_key": "saved-key", "music_folder": str(tmp_path), "database_path": str(tmp_path / "s.db")})
    monkeypatch.setenv("HINTS_NO_ENV_FILE", "1")
    cfg = load_config(env_file=str(tmp_path / "missing.env"))
    assert cfg.lastfm_api_key == "saved-key"
    assert cfg.music_folder == str(tmp_path)
    assert cfg.database_path == str(tmp_path / "s.db")

    monkeypatch.setenv("LASTFM_API_KEY", "ffffffffffffffffffffffffffffffff")
    assert load_config(env_file=str(tmp_path / "missing.env")).lastfm_api_key == "f" * 32


def test_first_run_shows_setup_and_saves_it(db_path, tmp_path):
    folder = tmp_path / "Music"
    folder.mkdir()
    cfg = Config(lastfm_api_key=None, database_path=db_path)

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            assert isinstance(app.screen, SetupScreen)
            app.screen.query_one("#setup-folder").value = str(folder)
            app.screen.query_one("#setup-key").value = GOOD_KEY
            app.screen.query_one("#setup-save").press()
            await pilot.pause()
            assert not isinstance(app.screen, SetupScreen)
            assert app.cfg.lastfm_api_key == GOOD_KEY
            assert app.cfg.music_folder == str(folder)

    asyncio.run(scenario())
    saved = settings.load_settings()
    assert saved["setup_done"] is True and saved["lastfm_api_key"] == GOOD_KEY


def test_bad_key_keeps_the_form_open(db_path):
    cfg = Config(lastfm_api_key=None, database_path=db_path)

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            app.screen.query_one("#setup-key").value = "oops"
            app.screen.query_one("#setup-save").press()
            await pilot.pause()
            assert isinstance(app.screen, SetupScreen)

    asyncio.run(scenario())
    assert not settings.load_settings().get("setup_done")


def test_setup_is_not_shown_again_once_done(db_path):
    settings.save_settings({"setup_done": True})
    cfg = Config(lastfm_api_key=None, database_path=db_path)

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            assert not isinstance(app.screen, SetupScreen)

    asyncio.run(scenario())
