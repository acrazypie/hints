"""hints: music recommendations from the files you own.

The core modules (config, db, lastfm, recommender, service, scanner) do not import
Flask, so the CLI and terminal UI work without it. Flask is only imported by
create_app().
"""

from __future__ import annotations

from .config import Config, load_config


def create_app(config: Config | None = None, lastfm_client=None):
    """Flask application factory. lastfm_client can be injected (used by tests)."""
    from flask import Flask

    from . import db
    from .routes import bp

    cfg = config or load_config()
    with db.connection(cfg.database_path):
        pass  # creates the database file and tables on startup

    app = Flask(__name__)
    app.config["MUSIC_CONFIG"] = cfg
    app.config["LASTFM_CLIENT"] = lastfm_client
    app.register_blueprint(bp)
    return app
