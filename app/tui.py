"""Terminal GUI (Textual). Same operations as the CLI and the web app."""

from __future__ import annotations

from pathlib import Path

from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Footer, Header, Input, Static, TabbedContent, TabPane

from . import db, scanner, service, settings
from .config import Config, load_config
from .lastfm import LastFMClient

LASTFM_HELP = """[b]2. A free Last.fm key[/b] (needed for recommendations, not for scanning)
  a) Open [link="https://www.last.fm/api/account/create"]https://www.last.fm/api/account/create[/link] and sign in or make a free account.
  b) Application name: hints
  c) Application description: Personal music recommendations
  d) Leave the callback URL and application homepage empty. Enter your email.
  e) Submit. The next page shows your 32-character API key. Copy it and paste it below.
  The key is not a password. It gives no access to your Last.fm account."""


class SetupScreen(Screen):
    """First-run setup: the music folder and the Last.fm key. Saved to the user's settings file."""

    BINDINGS = [("escape", "skip", "Skip for now")]

    def __init__(self, folder: str, api_key: str) -> None:
        super().__init__()
        self._folder = folder
        self._key = api_key

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id="setup"):
            yield Static("[b]Welcome to hints[/b]", classes="setup-title")
            yield Static("Two quick steps. You can change these any time with: hints setup")
            yield Static(
                "[b]1. Your music folder[/b]\n"
                "The folder that holds your music, for example ~/Music. hints reads the tags of "
                "your files. It never changes them."
            )
            yield Input(value=self._folder, placeholder="e.g. /home/you/Music", id="setup-folder")
            yield Static(LASTFM_HELP, classes="setup-help")
            yield Input(value=self._key, placeholder="32-character API key", id="setup-key")
            yield Static("", id="setup-error")
            with Horizontal(classes="row"):
                yield Button("Save", id="setup-save", variant="primary")
                yield Button("Skip for now", id="setup-skip")
        yield Footer()

    def action_skip(self) -> None:
        settings.save_settings({"setup_done": True})
        self.dismiss(False)

    @on(Button.Pressed, "#setup-skip")
    def _skip(self) -> None:
        self.action_skip()

    @on(Button.Pressed, "#setup-save")
    def _save(self) -> None:
        folder = self.query_one("#setup-folder", Input).value.strip()
        key = self.query_one("#setup-key", Input).value.strip()
        problems = settings.validate_setup(folder, key)
        if problems:
            self.query_one("#setup-error", Static).update("\n".join(problems))
            return
        settings.save_settings({
            "music_folder": str(Path(folder).expanduser()) if folder else None,
            "lastfm_api_key": key or None,
            "setup_done": True,
        })
        self.dismiss(True)


class MusicApp(App):
    TITLE = "hints"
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
        ("t", "change_theme", "Theme"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self, cfg: Config, force_setup: bool = False) -> None:
        super().__init__()
        self.cfg = cfg
        self.force_setup = force_setup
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
                    yield Input(value=self.cfg.music_folder or "", placeholder="Music folder, e.g. ~/Music", id="scan-path")
                    yield Button("Scan", id="scan-btn", variant="primary")
            with TabPane("Import profile", id="import"):
                with Horizontal(classes="row"):
                    yield Input(value="profile.json", placeholder="profile.json", id="import-path")
                    yield Button("Import", id="import-btn", variant="primary")
        yield Static("", id="log")
        yield Footer()

    def on_mount(self) -> None:
        saved_theme = settings.load_settings().get("theme")
        if saved_theme in self.available_themes:
            self.theme = saved_theme  # watch_theme saves it again, which is harmless
        self.query_one("#recs-table", DataTable).add_columns("ID", "Artist", "Score", "Because you have")
        self.query_one("#library-table", DataTable).add_columns("Artist", "Tracks", "Albums", "Genres")
        self._reload()
        if self.force_setup or not settings.load_settings().get("setup_done"):
            self.push_screen(SetupScreen(self.cfg.music_folder or "", self.cfg.lastfm_api_key or ""), self._after_setup)
        elif not self.cfg.lastfm_api_key:
            self._log("No Last.fm key yet: refresh is off. Run `hints setup` to add one.")
        else:
            self._log(f"Database: {self.cfg.database_path}")

    def watch_theme(self, theme_name: str) -> None:
        """Remember the theme whenever it changes (Ctrl+P, then "Change theme")."""
        if theme_name in self.available_themes:
            settings.save_settings({"theme": theme_name})

    def _after_setup(self, saved: bool) -> None:
        self.cfg = load_config()
        self.query_one("#scan-path", Input).value = self.cfg.music_folder or ""
        self._reload()
        if saved:
            self._log("Setup saved. Scan your folder in the Scan tab, then press r to refresh.")
        else:
            self._log("Setup skipped. Run `hints setup` any time to add your folder and key.")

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


def run_ui(cfg: Config, force_setup: bool = False) -> None:
    MusicApp(cfg, force_setup=force_setup).run()
