import json

import pytest

import hints
from app import db, playlists, service

TRACKS = [
    {"path": "/music/Radiohead/OK Computer/Airbag.mp3", "artist": "Radiohead", "title": "Airbag",
     "album": "OK Computer", "genre": "Rock", "duration": 284},
    {"path": "/music/Radiohead/OK Computer/Paranoid.mp3", "artist": "Radiohead", "title": "Paranoid Android",
     "album": "OK Computer", "genre": "Rock", "duration": None},
    {"path": "/music/Portishead/Dummy/Sour Times.flac", "artist": "Portishead", "title": "Sour Times",
     "album": "Dummy", "genre": "Trip Hop", "duration": 260},
]


@pytest.fixture()
def conn(tmp_path):
    path = str(tmp_path / "p.db")
    with db.connection(path) as c:
        db.replace_tracks(c, TRACKS)
        yield c


def test_m3u_lists_owned_tracks_and_comments_the_rest():
    entries = [
        {"name": "Radiohead", "tracks": [TRACKS[0], TRACKS[1]], "score": 1.0},
        {"name": "Burial", "tracks": [], "score": 0.5},
    ]
    text, owned, missing = playlists.build_m3u(entries)
    assert text.startswith("#EXTM3U\n")
    assert "#EXTINF:284,Radiohead - Airbag" in text
    assert "#EXTINF:-1,Radiohead - Paranoid Android" in text  # unknown duration
    assert "# not owned: Burial" in text
    assert (owned, missing) == (2, 1)


def test_m3u_rewrites_paths_for_a_device():
    text, _, _ = playlists.build_m3u(
        [{"name": "Portishead", "tracks": [TRACKS[2]]}], replace_from="/music/", replace_to="/sdcard/Music/"
    )
    assert "/sdcard/Music/Portishead/Dummy/Sour Times.flac" in text


def test_csv_and_json_include_search_links_for_everyone():
    entries = [{"name": "Burial", "tracks": [], "score": 0.9}]
    csv_text = playlists.build_csv(entries)
    assert "https://open.spotify.com/search/Burial" in csv_text
    assert "https://music.youtube.com/search?q=Burial" in csv_text
    data = json.loads(playlists.build_json("Mix", entries))
    assert data["name"] == "Mix"
    assert data["items"][0]["owned"] is False
    assert data["items"][0]["links"]["apple_music"].endswith("term=Burial")


def test_tracks_are_indexed_by_artist(conn):
    rows = db.tracks_for_artist(conn, "radiohead")
    assert [r["title"] for r in rows] == ["Airbag", "Paranoid Android"]  # ordered by album, title


def test_playlist_names_are_unique_and_keep_order(conn):
    items = [{"key": "portishead", "name": "Portishead", "score": 0.4},
             {"key": "radiohead", "name": "Radiohead", "score": 0.9}]
    db.create_playlist(conn, "Mix", "recommendations", items)
    with pytest.raises(ValueError):
        db.create_playlist(conn, "Mix", "recommendations", items)
    assert [i["name"] for i in db.get_playlist(conn, "Mix")["items"]] == ["Portishead", "Radiohead"]


def test_export_uses_the_saved_playlist(conn):
    db.create_playlist(conn, "Mix", "recommendations", [
        {"key": "radiohead", "name": "Radiohead", "score": 0.9},
        {"key": "burial", "name": "Burial", "score": 0.4},
    ])
    text, stats = service.export_playlist(conn, "Mix", "m3u")
    assert stats == {"owned_tracks": 2, "not_owned_artists": 1}
    with pytest.raises(service.ServiceError):
        service.export_playlist(conn, "Nope", "m3u")
    with pytest.raises(service.ServiceError):
        service.export_playlist(conn, "Mix", "xlsx")


def test_cli_create_export_and_list(tmp_path, monkeypatch, capsys):
    db_path = str(tmp_path / "cli.db")
    with db.connection(db_path) as c:
        db.replace_library(c, [{"artist": "Radiohead", "tracks": 2, "albums": [], "genres": []}])
        db.replace_tracks(c, TRACKS)
        db.save_recommendations(c, [
            {"key": "burial", "name": "Burial", "score": 1.0, "reasons": ["Radiohead"]},
            {"key": "radiohead", "name": "Radiohead", "score": 0.5, "reasons": []},
        ])
    monkeypatch.chdir(tmp_path)

    assert hints.main(["--db", db_path, "playlist", "create", "Discover"]) == 0
    assert hints.main(["--db", db_path, "playlist", "export", "Discover", "--format", "m3u"]) == 0
    out = (tmp_path / "Discover.m3u").read_text(encoding="utf-8")
    assert "/music/Radiohead/OK Computer/Airbag.mp3" in out
    assert "# not owned: Burial" in out

    assert hints.main(["--db", db_path, "playlist", "create", "Discover"]) == 1  # name taken
    assert hints.main(["--db", db_path, "playlist", "list"]) == 0
    assert "Discover" in capsys.readouterr().out
