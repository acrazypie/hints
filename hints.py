#!/usr/bin/env python3
"""Command-line entry point for the music discovery tools.

Examples:
    hints scan ~/Music          # write profile.json and load it into the database
    hints refresh               # rebuild recommendations (needs LASTFM_API_KEY)
    hints recs                  # list new recommendations
    hints recs --json           # the same, as JSON for scripts
    hints export Discover       # write Discover.m3u (or --format csv|json)
    hints like 12               # tell the recommender you like artist #12
    hints ui                    # open the terminal GUI
    hints serve                 # run the optional web app on http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

try:
    from app import db, scanner, service
    from app.config import load_config
except ModuleNotFoundError as exc:
    sys.exit(
        f"error: missing Python package '{exc.name}'. Activate the virtualenv and run:\n"
        "  pip install -r requirements.txt"
    )


def print_table(headers: list[str], rows: list[list[str]]) -> None:
    if not rows:
        print("(none)")
        return
    widths = [max(len(str(v)) for v in col) for col in zip(headers, *rows)]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print(fmt.format(*("-" * w for w in widths)))
    for row in rows:
        print(fmt.format(*(str(v) for v in row)))


def emit_list(args, headers: list[str], rows: list[list[str]], records: list[dict]) -> None:
    """Print a table, or a JSON array when --json is given (for scripts and other tools)."""
    if getattr(args, "json", False):
        print(json.dumps(records, ensure_ascii=False, indent=2))
    else:
        print_table(headers, rows)


def add_json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")


def add_export_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("name", help="saved playlist to export")
    parser.add_argument("--format", choices=["m3u", "csv", "json"], default="m3u")
    parser.add_argument("-o", "--output", help="file to write (default: NAME.<format>)")
    parser.add_argument("--replace-from", help="rewrite the start of each M3U path, e.g. /music/")
    parser.add_argument("--replace-to", help="... to this, e.g. /storage/emulated/0/Music/")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hints", description="hints: music recommendations from the files you own."
    )
    parser.add_argument(
        "--db", metavar="PATH", help="SQLite database (default: $DATABASE_PATH, then the saved setting, then ~/.local/share/hints/hints.db)"
    )
    sub = parser.add_subparsers(dest="command")  # no command: open the app

    p = sub.add_parser("scan", help="scan a music folder and write profile.json")
    p.add_argument("folder", nargs="?", help="music folder (default: the one set in `hints setup`)")
    p.add_argument("-o", "--output", default="profile.json", help="profile file to write")
    p.add_argument("--no-import", action="store_true", help="do not load the result into the database")

    p = sub.add_parser("import", help="load a profile.json into the database (replaces the library)")
    p.add_argument("profile", nargs="?", default="profile.json")

    p = sub.add_parser("library", help="list library artists")
    p.add_argument("--limit", type=int, default=50)
    add_json_flag(p)

    sub.add_parser("refresh", help="rebuild recommendations from Last.fm")

    p = sub.add_parser("recs", help="list recommendations")
    p.add_argument("--status", choices=db.STATUSES, default="new")
    p.add_argument("--limit", type=int, default=50)
    add_json_flag(p)

    p = sub.add_parser("like", help="mark a recommendation as liked")
    p.add_argument("id", type=int)

    p = sub.add_parser("dismiss", help="dismiss a recommendation (never shown again)")
    p.add_argument("id", type=int)

    p = sub.add_parser("playlist", help="recommended playlists and export")
    psub = p.add_subparsers(dest="playlist_command", required=True)

    c = psub.add_parser("create", help="save recommendations or liked artists as a playlist")
    c.add_argument("name")
    c.add_argument("--from", dest="source", choices=["recommendations", "liked"], default="recommendations",
                   help="recommendations (new and liked) or liked (only the artists you liked)")
    c.add_argument("--limit", type=int, default=25)

    pl = psub.add_parser("list", help="list saved playlists")
    add_json_flag(pl)

    r = psub.add_parser("remove", help="delete a saved playlist (asks first unless --yes)")
    r.add_argument("name")
    r.add_argument("--yes", action="store_true", help="delete without asking")

    s = psub.add_parser("show", help="show a playlist")
    s.add_argument("name")
    add_json_flag(s)

    add_export_args(psub.add_parser("export", help="export a playlist as M3U, CSV or JSON"))

    add_export_args(sub.add_parser("export", help="export a saved playlist as M3U, CSV or JSON (same as `playlist export`)"))

    p = sub.add_parser("serve", help="run the web app (development server)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)

    sub.add_parser("ui", help="open the terminal app (the default)")
    sub.add_parser("setup", help="set your music folder and Last.fm key")
    # Optional local extensions (folders with a hints_plugin.py). See app/plugins.py.
    from app import plugins

    COMMANDS.update(plugins.register_cli(sub))
    return parser


def cmd_scan(args, cfg) -> None:
    folder = args.folder or cfg.music_folder
    if not folder:
        raise ValueError("no music folder: pass one, or run `hints setup` to save it")
    root = Path(folder).expanduser()
    if not root.is_dir():
        raise ValueError(f"not a folder: {root}")
    print(f"Scanning {root} ...")
    profile, skipped, tracks = scanner.scan_folder(root)
    scanner.write_profile(Path(args.output), profile)
    print(f"{len(profile)} artists saved to {args.output} ({skipped} files skipped)")
    if not args.no_import:
        with db.connection(cfg.database_path) as conn:
            counts = db.replace_library(conn, profile)
            db.replace_tracks(conn, tracks)
        print(f"Loaded {counts['artists']} artists and {len(tracks)} tracks into {cfg.database_path}")


def cmd_import(args, cfg) -> None:
    with db.connection(cfg.database_path) as conn:
        counts = service.import_profile(conn, args.profile)
    print(f"Imported {counts['artists']} artists ({counts['tracks']} tracks) into {cfg.database_path}")


def cmd_library(args, cfg) -> None:
    with db.connection(cfg.database_path) as conn:
        artists = db.library_artists(conn)
    shown = artists[: args.limit]
    if not getattr(args, "json", False):
        print(f"{len(artists)} artists in library")
    rows = [
        [a["name"], a["tracks"], len(a["albums"]), ", ".join(a["genres"][:3])]
        for a in shown
    ]
    records = [
        {"artist": a["name"], "tracks": a["tracks"], "albums": len(a["albums"]), "genres": a["genres"]}
        for a in shown
    ]
    emit_list(args, ["ARTIST", "TRACKS", "ALBUMS", "GENRES"], rows, records)


def cmd_refresh(args, cfg) -> None:
    client = None
    if cfg.lastfm_api_key:
        from app.lastfm import LastFMClient

        client = LastFMClient(cfg.lastfm_api_key)

    def progress(i: int, total: int, name: str) -> None:
        print(f"[{i}/{total}] {name}", file=sys.stderr)

    with db.connection(cfg.database_path) as conn:
        result = service.refresh(conn, client, cfg, progress=progress)
    print(
        f"Refreshed: {result['sources']} sources, {result['candidates']} candidates, "
        f"{result['new']} new recommendations"
    )


def cmd_recs(args, cfg) -> None:
    with db.connection(cfg.database_path) as conn:
        recs = db.list_recommendations(conn, args.status)
    shown = recs[: args.limit]
    rows = [
        [r["id"], r["name"], f"{r['score']:.2f}", ", ".join(r["reasons"][:3])]
        for r in shown
    ]
    records = [
        {"id": r["id"], "artist": r["name"], "score": r["score"], "reasons": r["reasons"]}
        for r in shown
    ]
    emit_list(args, ["ID", "ARTIST", "SCORE", "BECAUSE YOU HAVE"], rows, records)


def _set_status(cfg, rec_id: int, status: str) -> None:
    with db.connection(cfg.database_path) as conn:
        if not db.set_status(conn, rec_id, status):
            raise ValueError(f"no recommendation with id {rec_id}")
    print(f"Recommendation {rec_id} marked {status}")


def cmd_like(args, cfg) -> None:
    _set_status(cfg, args.id, "liked")


def cmd_dismiss(args, cfg) -> None:
    _set_status(cfg, args.id, "dismissed")


def cmd_serve(args, cfg) -> None:
    from app import create_app

    app = create_app(cfg)
    print(f"Web app on http://{args.host}:{args.port} (Ctrl+C to stop)")
    app.run(host=args.host, port=args.port, debug=False)


def cmd_playlist(args, cfg) -> None:
    sub = args.playlist_command
    if sub == "create":
        with db.connection(cfg.database_path) as conn:
            result = service.create_recommended_playlist(conn, args.name, args.limit, args.source)
        kind = "liked artists" if args.source == "liked" else "recommended artists"
        print(f"Saved playlist {result['name']!r} with {result['items']} {kind}")
    elif sub == "remove":
        if not args.yes:
            if not sys.stdin.isatty():
                raise ValueError("refusing to delete without confirmation; add --yes")
            answer = input(f"Delete the playlist {args.name!r}? [y/N] ").strip().lower()
            if answer not in ("y", "yes"):
                print("Kept the playlist.")
                return
        with db.connection(cfg.database_path) as conn:
            service.remove_playlist(conn, args.name)
        print(f"Removed playlist {args.name!r}")
    elif sub == "list":
        with db.connection(cfg.database_path) as conn:
            rows = db.list_playlists(conn)
        emit_list(args, ["NAME", "SOURCE", "ARTISTS", "CREATED"],
                  [[r["name"], r["source"], r["items"], r["created_at"]] for r in rows],
                  [{"name": r["name"], "source": r["source"], "artists": r["items"], "created_at": r["created_at"]} for r in rows])
    elif sub == "show":
        with db.connection(cfg.database_path) as conn:
            playlist = db.get_playlist(conn, args.name)
            if playlist is None:
                raise ValueError(f"no playlist named {args.name!r}")
            owned = {i["key"]: len(db.tracks_for_artist(conn, i["key"])) for i in playlist["items"]}
        emit_list(args, ["#", "ARTIST", "SCORE", "OWNED TRACKS"],
                  [[n, i["name"], "" if i["score"] is None else f"{i['score']:.2f}", owned[i["key"]]]
                   for n, i in enumerate(playlist["items"], start=1)],
                  [{"rank": n, "artist": i["name"], "score": i["score"], "owned_tracks": owned[i["key"]]}
                   for n, i in enumerate(playlist["items"], start=1)])
    elif sub == "export":
        cmd_export(args, cfg)


def cmd_export(args, cfg) -> None:
    with db.connection(cfg.database_path) as conn:
        text, stats = service.export_playlist(conn, args.name, args.format, args.replace_from, args.replace_to)
    output = Path(args.output or f"{args.name}.{args.format}")
    output.write_text(text, encoding="utf-8")
    summary = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in stats.items())
    print(f"Wrote {output} ({summary})")


def cmd_ui(args, cfg) -> None:
    from app.tui import run_ui

    run_ui(cfg)


def cmd_setup(args, cfg) -> None:
    from app.tui import run_ui

    run_ui(cfg, force_setup=True)


COMMANDS = {
    "scan": cmd_scan,
    "import": cmd_import,
    "library": cmd_library,
    "refresh": cmd_refresh,
    "recs": cmd_recs,
    "like": cmd_like,
    "dismiss": cmd_dismiss,
    "playlist": cmd_playlist,
    "export": cmd_export,
    "serve": cmd_serve,
    "ui": cmd_ui,
    "setup": cmd_setup,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = load_config(database_path=args.db)
    try:
        COMMANDS[args.command or "ui"](args, cfg)
    except (service.ServiceError, ValueError, OSError, sqlite3.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ModuleNotFoundError as exc:
        print(
            f"error: missing Python package '{exc.name}'. Activate the virtualenv and run:\n"
            "  pip install -r requirements.txt",
            file=sys.stderr,
        )
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
