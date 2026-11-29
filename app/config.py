"""Configuration from environment variables (and an optional .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATABASE_PATH = "/data/app.db"


@dataclass(frozen=True)
class Config:
    lastfm_api_key: str | None
    database_path: str
    top_n: int = 50
    similar_limit: int = 30
    recommendation_limit: int = 100
    cache_days: int = 30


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
    load_env_file(env_file)
    return Config(
        lastfm_api_key=os.environ.get("LASTFM_API_KEY", "").strip() or None,
        database_path=database_path
        or os.environ.get("DATABASE_PATH", "").strip()
        or DEFAULT_DATABASE_PATH,
        top_n=_int_env("TOP_N", 50),
        similar_limit=_int_env("SIMILAR_LIMIT", 30),
    )
