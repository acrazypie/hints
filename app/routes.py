"""HTTP routes for the optional web app. Thin layer over service/db."""

from __future__ import annotations

import json

from flask import Blueprint, current_app, jsonify, render_template, request

from . import db, service
from .lastfm import LastFMClient

bp = Blueprint("main", __name__)


def _cfg():
    return current_app.config["MUSIC_CONFIG"]


def _client():
    injected = current_app.config.get("LASTFM_CLIENT")
    if injected is not None:
        return injected
    key = _cfg().lastfm_api_key
    return LastFMClient(key) if key else None


def _error(message: str, code: int = 400):
    return jsonify(error=message), code


@bp.get("/")
def index():
    with db.connection(_cfg().database_path) as conn:
        recs = db.list_recommendations(conn, "new")
    return render_template("index.html", recs=recs, has_key=bool(_cfg().lastfm_api_key))


@bp.get("/upload")
def upload_page():
    return render_template("upload.html")


@bp.post("/api/profile")
def upload_profile():
    """Accepts profile.json as a multipart file (field 'file') or as a JSON body."""
    try:
        if "file" in request.files:
            data = json.load(request.files["file"].stream)
        else:
            data = request.get_json(silent=True)
        profile = service.parse_profile(data)
    except ValueError as exc:
        return _error(f"invalid profile: {exc}")

    with db.connection(_cfg().database_path) as conn:
        counts = db.replace_library(conn, profile)
    return jsonify(counts)


@bp.post("/api/recommendations/refresh")
def refresh():
    try:
        with db.connection(_cfg().database_path) as conn:
            result = service.refresh(conn, _client(), _cfg())
    except service.ServiceError as exc:
        return _error(str(exc))
    return jsonify(result)


@bp.get("/api/recommendations")
def list_new():
    with db.connection(_cfg().database_path) as conn:
        recs = db.list_recommendations(conn, "new")
    return jsonify(recs)


@bp.post("/api/recommendations/<int:rec_id>/like")
def like(rec_id: int):
    return _set_status(rec_id, "liked")


@bp.post("/api/recommendations/<int:rec_id>/dismiss")
def dismiss(rec_id: int):
    return _set_status(rec_id, "dismissed")


def _set_status(rec_id: int, status: str):
    with db.connection(_cfg().database_path) as conn:
        ok = db.set_status(conn, rec_id, status)
    if not ok:
        return _error("recommendation not found", 404)
    return jsonify(id=rec_id, status=status)
