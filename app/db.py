"""SQLite storage using the standard sqlite3 module."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .recommender import normalise

STATUSES = ("new", "liked", "dismissed")

# similar_key stored for "Last.fm answered, nothing similar / unknown artist".
# It lets us cache empty answers too, so missing artists are not re-queried.
NO_RESULTS = ""

SCHEMA = """
CREATE TABLE IF NOT EXISTS library_artist (
    key        TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    tracks     INTEGER NOT NULL,
    albums     TEXT NOT NULL DEFAULT '[]',
    genres     TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS similar_cache (
    source_key   TEXT NOT NULL,
    similar_key  TEXT NOT NULL,
    source_name  TEXT NOT NULL,
    similar_name TEXT NOT NULL,
    match        REAL NOT NULL,
    fetched_at   TEXT NOT NULL,
    PRIMARY KEY (source_key, similar_key)
);

CREATE TABLE IF NOT EXISTS track (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    path       TEXT NOT NULL UNIQUE,
    artist     TEXT NOT NULL,
    artist_key TEXT NOT NULL,
    title      TEXT NOT NULL,
    album      TEXT,
    genre      TEXT,
    duration   INTEGER
);

CREATE INDEX IF NOT EXISTS ix_track_artist_key ON track (artist_key);

CREATE TABLE IF NOT EXISTS playlist (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE,
    source     TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS playlist_item (
    playlist_id INTEGER NOT NULL,
    position    INTEGER NOT NULL,
    artist_key  TEXT NOT NULL,
    artist_name TEXT NOT NULL,
    score       REAL,
    PRIMARY KEY (playlist_id, position)
);

CREATE TABLE IF NOT EXISTS recommendation (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    key        TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    score      REAL NOT NULL,
    reasons    TEXT NOT NULL DEFAULT '[]',
    status     TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'liked', 'dismissed')),
    created_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connection(path: str) -> Iterator[sqlite3.Connection]:
    """Open the database (creating it and its tables if needed), commit, close."""
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# --- library -----------------------------------------------------------------


def replace_library(conn: sqlite3.Connection, profile: list[dict], now: str | None = None) -> dict:
    """Replace the whole library with profile entries. Duplicate names are merged."""
    now = now or utc_now()
    merged: dict[str, dict] = {}
    for item in profile:
        name = str(item.get("artist", "")).strip()
        key = normalise(name)
        if not key:
            continue
        entry = merged.setdefault(
            key, {"name": name, "tracks": 0, "albums": set(), "genres": set()}
        )
        entry["tracks"] += int(item.get("tracks", 0))
        entry["albums"].update(str(a) for a in item.get("albums") or [])
        entry["genres"].update(str(g) for g in item.get("genres") or [])

    conn.execute("DELETE FROM library_artist")
    conn.executemany(
        "INSERT INTO library_artist (key, name, tracks, albums, genres, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                key,
                e["name"],
                e["tracks"],
                json.dumps(sorted(e["albums"]), ensure_ascii=False),
                json.dumps(sorted(e["genres"]), ensure_ascii=False),
                now,
            )
            for key, e in merged.items()
        ],
    )
    return {
        "artists": len(merged),
        "tracks": sum(e["tracks"] for e in merged.values()),
    }


def library_artists(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT key, name, tracks, albums, genres FROM library_artist "
        "ORDER BY tracks DESC, name COLLATE NOCASE"
    ).fetchall()
    return [
        {
            "key": r["key"],
            "name": r["name"],
            "tracks": r["tracks"],
            "albums": json.loads(r["albums"]),
            "genres": json.loads(r["genres"]),
        }
        for r in rows
    ]


# --- similar-artist cache ----------------------------------------------------


def get_cached_similar(
    conn: sqlite3.Connection, source_key: str, now: str, max_age_days: int = 30
) -> list[dict] | None:
    """Fresh cached similar artists, [] if cached as empty, None on a miss or stale entry."""
    cutoff = (datetime.fromisoformat(now) - timedelta(days=max_age_days)).isoformat(
        timespec="seconds"
    )
    rows = conn.execute(
        "SELECT similar_key, similar_name, match FROM similar_cache "
        "WHERE source_key = ? AND fetched_at >= ?",
        (source_key, cutoff),
    ).fetchall()
    if not rows:
        return None
    return [
        {"name": r["similar_name"], "match": r["match"]}
        for r in rows
        if r["similar_key"] != NO_RESULTS
    ]


def store_similar(
    conn: sqlite3.Connection,
    source_key: str,
    source_name: str,
    items: list[dict],
    now: str | None = None,
) -> None:
    now = now or utc_now()
    conn.execute("DELETE FROM similar_cache WHERE source_key = ?", (source_key,))
    rows = [
        (source_key, normalise(i["name"]), source_name, i["name"], float(i["match"]), now)
        for i in items
        if normalise(i["name"])
    ]
    if not rows:
        rows = [(source_key, NO_RESULTS, source_name, "", 0.0, now)]
    conn.executemany(
        "INSERT OR REPLACE INTO similar_cache VALUES (?, ?, ?, ?, ?, ?)", rows
    )


# --- recommendations ---------------------------------------------------------


def keys_with_status(conn: sqlite3.Connection, status: str) -> set[str]:
    return {
        r["key"]
        for r in conn.execute("SELECT key FROM recommendation WHERE status = ?", (status,))
    }


def save_recommendations(
    conn: sqlite3.Connection,
    ranked: list[dict],
    limit: int = 100,
    now: str | None = None,
) -> dict:
    """Store the top `limit` candidates as 'new'.

    Liked rows keep their status and get fresh scores. Dismissed rows are never
    touched and never come back. Stale 'new' rows that fell out of the top list
    are removed.
    """
    now = now or utc_now()
    statuses = {
        r["key"]: r["status"]
        for r in conn.execute("SELECT key, status FROM recommendation")
    }

    for c in ranked:
        if statuses.get(c["key"]) == "liked":
            conn.execute(
                "UPDATE recommendation SET score = ?, reasons = ? WHERE key = ?",
                (c["score"], json.dumps(c["reasons"], ensure_ascii=False), c["key"]),
            )

    eligible = [c for c in ranked if statuses.get(c["key"]) in (None, "new")][:limit]
    for c in eligible:
        conn.execute(
            "INSERT INTO recommendation (key, name, score, reasons, status, created_at) "
            "VALUES (?, ?, ?, ?, 'new', ?) "
            "ON CONFLICT(key) DO UPDATE SET name = excluded.name, "
            "score = excluded.score, reasons = excluded.reasons "
            "WHERE recommendation.status = 'new'",
            (c["key"], c["name"], c["score"], json.dumps(c["reasons"], ensure_ascii=False), now),
        )

    keep = [c["key"] for c in eligible]
    if keep:
        placeholders = ",".join("?" * len(keep))
        conn.execute(
            f"DELETE FROM recommendation WHERE status = 'new' AND key NOT IN ({placeholders})",
            keep,
        )
    else:
        conn.execute("DELETE FROM recommendation WHERE status = 'new'")
    return {"saved": len(eligible)}


def list_recommendations(conn: sqlite3.Connection, status: str = "new") -> list[dict]:
    rows = conn.execute(
        "SELECT id, key, name, score, reasons, status, created_at FROM recommendation "
        "WHERE status = ? ORDER BY score DESC, name COLLATE NOCASE",
        (status,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "key": r["key"],
            "name": r["name"],
            "score": r["score"],
            "reasons": json.loads(r["reasons"]),
            "status": r["status"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def set_status(conn: sqlite3.Connection, rec_id: int, status: str) -> bool:
    if status not in STATUSES:
        raise ValueError(f"unknown status: {status}")
    cur = conn.execute("UPDATE recommendation SET status = ? WHERE id = ?", (status, rec_id))
    return cur.rowcount > 0


# --- tracks (file index from scan) -------------------------------------------


def replace_tracks(conn: sqlite3.Connection, tracks: list[dict]) -> int:
    """Replace the track index with the files of the latest scan."""
    conn.execute("DELETE FROM track")
    rows = {}
    for t in tracks:  # a path appears once, even if the scan saw it twice
        rows[t["path"]] = (
            t["path"],
            t["artist"],
            normalise(t["artist"]),
            t["title"],
            t.get("album"),
            t.get("genre"),
            t.get("duration"),
        )
    conn.executemany(
        "INSERT INTO track (path, artist, artist_key, title, album, genre, duration) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        list(rows.values()),
    )
    return len(rows)


def tracks_for_artist(conn: sqlite3.Connection, artist_key: str) -> list[dict]:
    rows = conn.execute(
        "SELECT path, artist, title, album, genre, duration FROM track "
        "WHERE artist_key = ? ORDER BY album, title",
        (artist_key,),
    ).fetchall()
    return [dict(r) for r in rows]


# --- playlists ----------------------------------------------------------------


def create_playlist(conn: sqlite3.Connection, name: str, source: str, items: list[dict], now: str | None = None) -> int:
    """items: [{"key", "name", "score"}]. Raises ValueError if the name is taken."""
    if conn.execute("SELECT 1 FROM playlist WHERE name = ?", (name,)).fetchone():
        raise ValueError(f"a playlist named {name!r} already exists")
    cur = conn.execute(
        "INSERT INTO playlist (name, source, created_at) VALUES (?, ?, ?)",
        (name, source, now or utc_now()),
    )
    playlist_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO playlist_item (playlist_id, position, artist_key, artist_name, score) VALUES (?, ?, ?, ?, ?)",
        [(playlist_id, i, it["key"], it["name"], it.get("score")) for i, it in enumerate(items, start=1)],
    )
    return playlist_id


def delete_playlist(conn: sqlite3.Connection, name: str) -> bool:
    """Remove a saved playlist and its artists. Returns False if there was no such playlist."""
    row = conn.execute("SELECT id FROM playlist WHERE name = ?", (name,)).fetchone()
    if row is None:
        return False
    conn.execute("DELETE FROM playlist_item WHERE playlist_id = ?", (row["id"],))
    conn.execute("DELETE FROM playlist WHERE id = ?", (row["id"],))
    return True


def list_playlists(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT p.name, p.source, p.created_at, COUNT(i.position) AS items FROM playlist p "
        "LEFT JOIN playlist_item i ON i.playlist_id = p.id GROUP BY p.id ORDER BY p.created_at"
    ).fetchall()
    return [dict(r) for r in rows]


def get_playlist(conn: sqlite3.Connection, name: str) -> dict | None:
    row = conn.execute("SELECT id, name, source, created_at FROM playlist WHERE name = ?", (name,)).fetchone()
    if row is None:
        return None
    items = conn.execute(
        "SELECT artist_key, artist_name, score FROM playlist_item WHERE playlist_id = ? ORDER BY position",
        (row["id"],),
    ).fetchall()
    return {
        "name": row["name"],
        "source": row["source"],
        "created_at": row["created_at"],
        "items": [{"key": i["artist_key"], "name": i["artist_name"], "score": i["score"]} for i in items],
    }
