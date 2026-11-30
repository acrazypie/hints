import asyncio
import json

from app import db
from app.config import Config
from app.tui import MusicApp
from hints import main


def test_cli_import_recs_like_dismiss(tmp_path, profile, db_path, capsys):
    profile_file = tmp_path / "profile.json"
    profile_file.write_text(json.dumps(profile), encoding="utf-8")

    assert main(["--db", db_path, "import", str(profile_file)]) == 0
    assert main(["--db", db_path, "library"]) == 0
    assert "Radiohead" in capsys.readouterr().out

    with db.connection(db_path) as conn:
        db.save_recommendations(
            conn, [{"key": "thom yorke", "name": "Thom Yorke", "score": 1.0, "reasons": ["Radiohead"]}]
        )
        rec_id = db.list_recommendations(conn, "new")[0]["id"]

    assert main(["--db", db_path, "recs"]) == 0
    assert "Thom Yorke" in capsys.readouterr().out
    assert main(["--db", db_path, "like", str(rec_id)]) == 0
    assert main(["--db", db_path, "dismiss", "999"]) == 1  # unknown id is an error
    assert main(["--db", db_path, "recs", "--status", "liked"]) == 0
    assert "Thom Yorke" in capsys.readouterr().out


def test_cli_refresh_without_key_fails_cleanly(tmp_path, monkeypatch, capsys, profile):
    monkeypatch.delenv("LASTFM_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)  # no .env here
    db_path = str(tmp_path / "x.db")
    profile_file = tmp_path / "profile.json"
    profile_file.write_text(json.dumps(profile), encoding="utf-8")
    main(["--db", db_path, "import", str(profile_file)])
    assert main(["--db", db_path, "refresh"]) == 1
    assert "LASTFM_API_KEY" in capsys.readouterr().err


def test_tui_starts_and_shows_recommendations(db_path, profile):
    cfg = Config(lastfm_api_key=None, database_path=db_path)
    with db.connection(db_path) as conn:
        db.replace_library(conn, profile)
        db.save_recommendations(
            conn, [{"key": "massive attack", "name": "Massive Attack", "score": 0.8, "reasons": ["Portishead"]}]
        )

    async def scenario():
        app = MusicApp(cfg)
        async with app.run_test() as pilot:
            await pilot.pause()
            table = app.query_one("#recs-table")
            assert table.row_count == 1
            await pilot.press("l")  # like the selected row
            await pilot.pause()

    asyncio.run(scenario())
    with db.connection(db_path) as conn:
        assert [r["name"] for r in db.list_recommendations(conn, "liked")] == ["Massive Attack"]


def test_cli_json_output_and_export(tmp_path, profile, db_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    profile_file = tmp_path / "profile.json"
    profile_file.write_text(json.dumps(profile), encoding="utf-8")
    assert main(["--db", db_path, "import", str(profile_file)]) == 0
    with db.connection(db_path) as conn:
        db.save_recommendations(
            conn, [{"key": "thom yorke", "name": "Thom Yorke", "score": 1.0, "reasons": ["Radiohead"]}]
        )
    capsys.readouterr()

    assert main(["--db", db_path, "recs", "--json"]) == 0
    records = json.loads(capsys.readouterr().out)
    assert records[0]["artist"] == "Thom Yorke"
    assert records[0]["score"] == 1.0
    assert records[0]["reasons"] == ["Radiohead"]

    assert main(["--db", db_path, "library", "--json"]) == 0
    library = json.loads(capsys.readouterr().out)
    assert any(item["artist"] == "Radiohead" for item in library)

    assert main(["--db", db_path, "playlist", "create", "Discover"]) == 0
    capsys.readouterr()
    assert main(["--db", db_path, "playlist", "list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["name"] == "Discover"
    assert main(["--db", db_path, "playlist", "show", "Discover", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["rank"] == 1

    assert main(["--db", db_path, "export", "Discover"]) == 0
    assert (tmp_path / "Discover.m3u").exists()
    assert main(["--db", db_path, "export", "Discover", "--format", "csv", "-o", "out.csv"]) == 0
    assert (tmp_path / "out.csv").exists()
    assert main(["--db", db_path, "export", "Missing"]) == 1
