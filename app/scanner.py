"""Read artist/album/genre tags from a music folder with mutagen."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from mutagen import File as MutagenFile

AUDIO_EXT = {".mp3", ".flac", ".m4a", ".wav", ".ape", ".ogg", ".dsf", ".dff"}


def first_tag(audio, *keys):
    for key in keys:
        value = audio.get(key)
        if value:
            return str(value[0]).strip()
    return None


def scan_folder(root: Path) -> tuple[list[dict], int, list[dict]]:
    """Return (profile, skipped_files, tracks).

    profile: one entry per artist, sorted by track count, descending.
    tracks: one entry per playable file, with its path (used for M3U export).
    """
    artists = defaultdict(lambda: {"tracks": 0, "albums": set(), "genres": set()})
    tracks: list[dict] = []
    skipped = 0

    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in AUDIO_EXT:
            continue
        try:
            audio = MutagenFile(path, easy=True)
        except Exception:
            audio = None
        if not audio:
            skipped += 1
            continue

        artist = first_tag(audio, "albumartist", "artist")
        if not artist:
            skipped += 1
            continue

        entry = artists[artist]
        entry["tracks"] += 1
        album = first_tag(audio, "album")
        genre = first_tag(audio, "genre")
        length = getattr(getattr(audio, "info", None), "length", None)
        tracks.append({
            "path": str(path.resolve()),
            "artist": artist,
            "title": first_tag(audio, "title") or path.stem,
            "album": album,
            "genre": genre,
            "duration": round(length) if length else None,
        })
        if album:
            entry["albums"].add(album)
        if genre:
            entry["genres"].add(genre)

    profile = [
        {
            "artist": name,
            "tracks": data["tracks"],
            "albums": sorted(data["albums"]),
            "genres": sorted(data["genres"]),
        }
        for name, data in sorted(
            artists.items(), key=lambda kv: (-kv[1]["tracks"], kv[0].casefold())
        )
    ]
    return profile, skipped, tracks


def write_profile(path: Path, profile: list[dict]) -> None:
    path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
