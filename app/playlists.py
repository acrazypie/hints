"""Playlist formats: M3U (owned files only), CSV and JSON (with search links for every artist).

These functions take plain data and do no I/O, so they are easy to test.
"""

from __future__ import annotations

import csv
import io
import json
from urllib.parse import quote


def search_links(name: str) -> dict[str, str]:
    """Search pages on the big streaming services. They are plain URLs; no account or key is needed."""
    q = quote(name)
    return {
        "spotify": f"https://open.spotify.com/search/{q}",
        "apple_music": f"https://music.apple.com/search?term={q}",
        "youtube_music": f"https://music.youtube.com/search?q={q}",
    }


def rewrite_path(path: str, replace_from: str | None, replace_to: str | None) -> str:
    """Rewrite the start of a path, e.g. /music/ -> /storage/emulated/0/Music/ for a phone."""
    if replace_from and path.startswith(replace_from):
        return (replace_to or "") + path[len(replace_from):]
    return path


def build_m3u(entries: list[dict], replace_from: str | None = None, replace_to: str | None = None) -> tuple[str, int, int]:
    """entries: [{"name", "tracks": [track dicts]}]. Returns (text, owned_tracks, artists_not_owned).

    Artists you don't own have no file, so they become comments (#) that players ignore.
    """
    lines = ["#EXTM3U"]
    owned = missing = 0
    for entry in entries:
        if not entry["tracks"]:
            missing += 1
            lines.append(f"# not owned: {entry['name']}")
            continue
        for t in entry["tracks"]:
            lines.append(f"#EXTINF:{t.get('duration') or -1},{t['artist']} - {t['title']}")
            lines.append(rewrite_path(t["path"], replace_from, replace_to))
            owned += 1
    return "\n".join(lines) + "\n", owned, missing


def build_csv(entries: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["position", "artist", "score", "owned_tracks", "spotify", "apple_music", "youtube_music"])
    for i, entry in enumerate(entries, start=1):
        links = search_links(entry["name"])
        writer.writerow([
            i, entry["name"], entry.get("score") if entry.get("score") is not None else "",
            len(entry["tracks"]), links["spotify"], links["apple_music"], links["youtube_music"],
        ])
    return buf.getvalue()


def build_json(name: str, entries: list[dict]) -> str:
    data = {
        "name": name,
        "items": [
            {
                "position": i,
                "artist": e["name"],
                "score": e.get("score"),
                "owned": bool(e["tracks"]),
                "tracks": [{"title": t["title"], "album": t.get("album"), "path": t["path"]} for t in e["tracks"]],
                "links": search_links(e["name"]),
            }
            for i, e in enumerate(entries, start=1)
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
