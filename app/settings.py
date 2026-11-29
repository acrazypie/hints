"""Settings saved by the first-run setup (`hints setup`), kept in the user's config folder.

The file holds the music folder and the Last.fm key. It is readable only by you (chmod 600).
Environment variables and .env still win over it.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

API_KEY_PATTERN = re.compile(r"^[0-9a-fA-F]{32}$")


def settings_path() -> Path:
    override = os.environ.get("HINTS_SETTINGS", "").strip()
    return Path(override) if override else Path.home() / ".config" / "hints" / "settings.json"


def load_settings() -> dict:
    path = settings_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(changes: dict) -> Path:
    """Merge `changes` into the saved settings. Empty values are removed."""
    path = settings_path()
    data = load_settings()
    for key, value in changes.items():
        if value in (None, ""):
            data.pop(key, None)
        else:
            data[key] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass  # e.g. Windows: permissions work differently
    return path


def validate_setup(folder: str, api_key: str) -> list[str]:
    """Human-readable problems with the setup form. An empty list means it can be saved."""
    problems = []
    folder = folder.strip()
    if folder and not Path(folder).expanduser().is_dir():
        problems.append(f"That folder does not exist: {folder}")
    api_key = api_key.strip()
    if api_key and not API_KEY_PATTERN.match(api_key):
        problems.append("A Last.fm API key is 32 letters and numbers. Check the copy-paste.")
    return problems
