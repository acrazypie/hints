"""Configuration from environment variables (and an optional .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATABASE_PATH = str(Path.home() / ".local" / "share" / "hints" / "hints.db")


@dataclass(frozen=True)
class Config:
    lastfm_api_key: str | None
    database_path: str
    top_n: int = 50
    similar_limit: int = 30
    recommendation_limit: int = 100
    cache_days: int = 30
    music_folder: str | None = None


def is_api_key(value: str) -> bool:
    """Last.fm keys are 32 hexadecimal characters."""
    return len(value) == 32 and all(c in "0123456789abcdefABCDEF" for c in value)


def load_env_file(path: str | Path = ".env") -> None:
    """Load KEY=VALUE lines into os.environ. Real environment variables win."""
    env_path = Path(path)
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    return int(raw) if raw else default


def load_config(env_file: str | Path = ".env", database_path: str | None = None) -> Config:
    """Order of precedence: command-line flag, environment (or .env), saved setup, default."""
    from .settings import load_settings

    load_env_file(env_file)
    saved = load_settings()
    env_key = os.environ.get("LASTFM_API_KEY", "").strip()
    if not is_api_key(env_key):  # empty or a placeholder such as "your_lastfm_api_key_here"
        env_key = ""
    return Config(
        lastfm_api_key=env_key or saved.get("lastfm_api_key") or None,
        database_path=database_path
        or os.environ.get("DATABASE_PATH", "").strip()
        or saved.get("database_path")
        or DEFAULT_DATABASE_PATH,
        top_n=_int_env("TOP_N", 50),
        similar_limit=_int_env("SIMILAR_LIMIT", 30),
        music_folder=saved.get("music_folder") or None,
    )
