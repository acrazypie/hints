"""Use cases shared by the CLI, the terminal UI and the web app."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from pathlib import Path

from . import db, recommender
from .config import Config


class ServiceError(Exception):
    """A user-facing problem (missing API key, empty library, bad input)."""


def parse_profile(data) -> list[dict]:
    """Check that data has the profile.json shape and return it."""
    if not isinstance(data, list):
        raise ValueError("profile must be a JSON list of artist objects")
    for i, item in enumerate(data):
        if not isinstance(item, dict) or not isinstance(item.get("artist"), str) or not item["artist"].strip():
            raise ValueError(f"entry {i} has no 'artist' name")
        if not isinstance(item.get("tracks", 0), int) or isinstance(item.get("tracks", 0), bool):
            raise ValueError(f"entry {i} ({item['artist']!r}) has a non-integer 'tracks'")
    return data


def import_profile(conn: sqlite3.Connection, path: str | Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return db.replace_library(conn, parse_profile(data))


def _similar_for(conn, client, src: recommender.Source, cfg: Config, now: str) -> list[dict]:
    cached = db.get_cached_similar(conn, src.key, now, cfg.cache_days)
    if cached is not None:
        return cached
    result = client.similar_artists(src.name, limit=cfg.similar_limit)
    if result is None:  # error: skip this source, do not cache
        return []
    db.store_similar(conn, src.key, src.name, result, now)
    return result


def refresh(
    conn: sqlite3.Connection,
    client,
    cfg: Config,
    now: str | None = None,
    progress: Callable[[int, int, str], None] | None = None,
) -> dict:
    """Rebuild recommendations from the library and Last.fm (v1 algorithm)."""
    if client is None:
        raise ServiceError("LASTFM_API_KEY is not set (add it to .env or the environment)")
    now = now or db.utc_now()

    library = db.library_artists(conn)
    if not library:
        raise ServiceError("the library is empty: scan a folder or import a profile first")

    sources = recommender.top_sources(library, cfg.top_n)
    sources = recommender.add_liked_sources(sources, db.list_recommendations(conn, "liked"))

    similar: dict[str, list[dict]] = {}
    for i, src in enumerate(sources, start=1):
        if progress:
            progress(i, len(sources), src.name)
        similar[src.key] = _similar_for(conn, client, src, cfg, now)

    ranked = recommender.score_candidates(
        sources,
        similar,
        library_keys={a["key"] for a in library},
        excluded_keys=db.keys_with_status(conn, "dismissed"),
    )
    db.save_recommendations(conn, ranked, cfg.recommendation_limit, now)
    return {
        "library_artists": len(library),
        "sources": len(sources),
        "candidates": len(ranked),
        "new": len(db.list_recommendations(conn, "new")),
    }


PLAYLIST_SOURCES = {"recommendations", "liked"}


def create_recommended_playlist(conn, name: str, limit: int = 25, source: str = "recommendations") -> dict:
    """Save a named playlist.

    source "recommendations": your top new or liked recommendations.
    source "liked": only the artists you liked (all of them, best score first, up to `limit`).
    """
    if source not in PLAYLIST_SOURCES:
        raise ServiceError(f"unknown source {source!r}; choose recommendations or liked")
    if source == "liked":
        recs = db.list_recommendations(conn, "liked")
    else:
        recs = db.list_recommendations(conn, "new") + db.list_recommendations(conn, "liked")
    recs.sort(key=lambda r: -r["score"])
    items = [{"key": r["key"], "name": r["name"], "score": r["score"]} for r in recs[:limit]]
    if not items:
        message = "you have not liked any artists yet" if source == "liked" else "no recommendations yet: run refresh first"
        raise ServiceError(message)
    try:
        db.create_playlist(conn, name, source, items)
    except ValueError as exc:
        raise ServiceError(str(exc)) from exc
    return {"name": name, "items": len(items)}


def remove_playlist(conn, name: str) -> None:
    if not db.delete_playlist(conn, name):
        raise ServiceError(f"no playlist named {name!r}")


def export_playlist(conn, name: str, fmt: str, replace_from: str | None = None, replace_to: str | None = None) -> tuple[str, dict]:
    """Return (file_text, stats) for a saved playlist. fmt: m3u, csv or json."""
    from . import playlists

    playlist = db.get_playlist(conn, name)
    if playlist is None:
        raise ServiceError(f"no playlist named {name!r}")
    entries = [
        {
            "key": item["key"],
            "name": item["name"],
            "score": item["score"],
            "tracks": db.tracks_for_artist(conn, item["key"]),
        }
        for item in playlist["items"]
    ]
    if fmt == "m3u":
        text, owned, missing = playlists.build_m3u(entries, replace_from, replace_to)
        return text, {"owned_tracks": owned, "not_owned_artists": missing}
    if fmt == "csv":
        return playlists.build_csv(entries), {"artists": len(entries)}
    if fmt == "json":
        return playlists.build_json(name, entries), {"artists": len(entries)}
    raise ServiceError(f"unknown format {fmt!r}")
