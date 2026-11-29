"""Terminal GUI (Textual). Same operations as the CLI and the web app."""

from __future__ import annotations

from pathlib import Path

from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, DataTable, Footer, Header, Input, Static, TabbedContent, TabPane

from . import db, scanner, service
from .config import Config
from .lastfm import LastFMClient


class MusicApp(App):
    TITLE = "Music Discovery"
    CSS = """
    Horizontal.row { height: auto; padding: 1 1 0 1; }
    Input { width: 1fr; }
    Button { margin-left: 1; }
    #log { height: auto; padding: 1 1; color: $text-muted; }
    """
    BINDINGS = [
        ("r", "refresh", "Refresh"),
        ("l", "feedback('liked')", "Like"),
        ("d", "feedback('dismissed')", "Dismiss"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.cfg = cfg
        self._rec_ids: list[int] = []

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(initial="recs"):
            with TabPane("Recommendations", id="recs"):
                yield DataTable(id="recs-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Library", id="library"):
                yield DataTable(id="library-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Scan folder", id="scan"):
                with Horizontal(classes="row"):
                    yield Input(placeholder="Music folder, e.g. ~/Music", id="scan-path")
                    yield Button("Scan", id="scan-btn", variant="primary")
            with TabPane("Import profile", id="import"):
                with Horizontal(classes="row"):
                    yield Input(value="profile.json", placeholder="profile.json", id="import-path")
                    yield Button("Import", id="import-btn", variant="primary")
        yield Static("", id="log")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#recs-table", DataTable).add_columns("ID", "Artist", "Score", "Because you have")
        self.query_one("#library-table", DataTable).add_columns("Artist", "Tracks", "Albums", "Genres")
        self._reload()
        if not self.cfg.lastfm_api_key:
            self._log("LASTFM_API_KEY is not set: refresh is disabled (add it to .env).")
        else:
            self._log(f"Database: {self.cfg.database_path}")

    # --- helpers -----------------------------------------------------------

    def _log(self, message: str) -> None:
        self.query_one("#log", Static).update(message)

    def _reload(self) -> None:
        with db.connection(self.cfg.database_path) as conn:
            recs = db.list_recommendations(conn, "new")
            library = db.library_artists(conn)

        table = self.query_one("#recs-table", DataTable)
        table.clear()
        self._rec_ids = []
        for r in recs:
            self._rec_ids.append(r["id"])
            table.add_row(
                str(r["id"]), r["name"], f"{r['score']:.2f}", ", ".join(r["reasons"][:4])
            )

        lib = self.query_one("#library-table", DataTable)
        lib.clear()
        for a in library:
            lib.add_row(a["name"], str(a["tracks"]), str(len(a["albums"])), ", ".join(a["genres"][:3]))

    def _finish_job(self, message: str) -> None:
        self._reload()
        self._log(message)

    # --- actions -----------------------------------------------------------

    def action_feedback(self, status: str) -> None:
        table = self.query_one("#recs-table", DataTable)
        if not self._rec_ids or table.cursor_row < 0:
            return
        rec_id = self._rec_ids[table.cursor_row]
        with db.connection(self.cfg.database_path) as conn:
            db.set_status(conn, rec_id, status)
        self._reload()
        self._log(f"Recommendation {rec_id} marked {status}.")

    def action_refresh(self) -> None:
        self._run_refresh()

    @work(thread=True, exclusive=True, group="refresh")
    def _run_refresh(self) -> None:
        self.call_from_thread(self._log, "Refreshing recommendations from Last.fm ...")
        try:
            client = LastFMClient(self.cfg.lastfm_api_key) if self.cfg.lastfm_api_key else None
            with db.connection(self.cfg.database_path) as conn:
                result = service.refresh(conn, client, self.cfg)
            message = f"Refreshed: {result['new']} new recommendations."
        except Exception as exc:  # shown in the log line, not a crash
            message = f"Refresh failed: {exc}"
        self.call_from_thread(self._finish_job, message)

    @on(Button.Pressed, "#scan-btn")
    def _on_scan(self) -> None:
        folder = self.query_one("#scan-path", Input).value.strip()
        self._run_scan(folder)

    @work(thread=True, exclusive=True, group="scan")
    def _run_scan(self, folder: str) -> None:
        self.call_from_thread(self._log, f"Scanning {folder} ...")
        try:
            root = Path(folder).expanduser()
            if not root.is_dir():
                raise ValueError(f"not a folder: {folder}")
            profile, skipped, tracks = scanner.scan_folder(root)
            scanner.write_profile(Path("profile.json"), profile)
            with db.connection(self.cfg.database_path) as conn:
                counts = db.replace_library(conn, profile)
                db.replace_tracks(conn, tracks)
            message = (
                f"Scanned {counts['artists']} artists ({skipped} files skipped). "
                "Saved profile.json and updated the library."
            )
        except Exception as exc:
            message = f"Scan failed: {exc}"
        self.call_from_thread(self._finish_job, message)

    @on(Button.Pressed, "#import-btn")
    def _on_import(self) -> None:
        path = self.query_one("#import-path", Input).value.strip()
        self._run_import(path)

    @work(thread=True, exclusive=True, group="import")
    def _run_import(self, path: str) -> None:
        try:
            with db.connection(self.cfg.database_path) as conn:
                counts = service.import_profile(conn, path)
            message = f"Imported {counts['artists']} artists from {path}."
        except Exception as exc:
            message = f"Import failed: {exc}"
        self.call_from_thread(self._finish_job, message)


def run_ui(cfg: Config) -> None:
    MusicApp(cfg).run()
