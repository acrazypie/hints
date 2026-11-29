"""Terminal app (Textual). Covers the same features as the CLI."""

from __future__ import annotations

import threading
from pathlib import Path

from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, DataTable, Footer, Header, Input, Select, Static, TabbedContent, TabPane

from . import db, plugins, scanner, service, settings
from .config import Config, load_config
from .lastfm import LastFMClient

LASTFM_HELP = """[b]2. A free Last.fm key[/b] (needed for recommendations, not for scanning)
  a) Open [link="https://www.last.fm/api/account/create"]https://www.last.fm/api/account/create[/link] and sign in or make a free account.
  b) Application name: hints
  c) Application description: Personal music recommendations
  d) Leave the callback URL and application homepage empty. Enter your email.
  e) Submit. The next page shows your 32-character API key. Copy it and paste it below.
  The key is not a password. It gives no access to your Last.fm account."""

EXPORT_FORMATS = ["m3u", "csv", "json"]
VIEWS = ["new", "liked", "dismissed"]


def masked(key: str | None) -> str:
    if not key:
        return "not set"
    return "*" * 28 + key[-4:]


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


class ConfirmScreen(ModalScreen[bool]):
    """A yes/no question. Dismisses with True for yes, False for no."""

    BINDINGS = [("escape", "answer(False)", "No")]

    def __init__(self, question: str) -> None:
        super().__init__()
        self._question = question

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="confirm"):
            yield Static(self._question)
            with Horizontal(classes="row"):
                yield Button("Yes, delete", id="confirm-yes", variant="error")
                yield Button("No", id="confirm-no", variant="primary")

    def action_answer(self, value: bool) -> None:
        self.dismiss(value)

    @on(Button.Pressed, "#confirm-yes")
    def _yes(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#confirm-no")
    def _no(self) -> None:
        self.dismiss(False)


class MusicApp(App):
    TITLE = "hints"
    CSS = """
    Horizontal.row { height: auto; padding: 1 1 0 1; }
    Input { width: 1fr; }
    Select { width: 24; }
    Button { margin-left: 1; }
    .pad { padding: 1 1 0 1; }
    #log { height: auto; padding: 1 1; color: $text-muted; }
    #web-info { padding: 1 1; }
    """
    BINDINGS = [
        ("r", "refresh", "Refresh"),
        ("l", "feedback('liked')", "Like"),
        ("d", "feedback('dismissed')", "Hide"),
        ("u", "feedback('new')", "Undo"),
        ("v", "cycle_view", "View"),
        ("s", "setup", "Setup"),
        ("t", "change_theme", "Theme"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self, cfg: Config, force_setup: bool = False) -> None:
        super().__init__()
        self.cfg = cfg
        self.force_setup = force_setup
        self._rec_ids: list[int] = []
        self._view = "new"
        self._playlist_names: list[str] = []
        self._server = None

    # --- layout ------------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(initial="recs"):
            with TabPane("Recommendations", id="recs"):
                yield Static("", id="rec-view", classes="pad")
                yield DataTable(id="recs-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Library", id="library"):
                yield Input(placeholder="Filter artists", id="lib-filter")
                yield DataTable(id="library-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Playlists", id="playlists"):
                with Horizontal(classes="row"):
                    yield Input(placeholder="New playlist name", id="pl-name")
                    yield Button("From recommendations", id="pl-create", variant="primary")
                    yield Button("From liked artists", id="pl-create-liked")
                yield DataTable(id="pl-table", cursor_type="row", zebra_stripes=True)
                with Horizontal(classes="row"):
                    yield Button("Show artists", id="pl-show")
                    yield Button("Remove", id="pl-remove", variant="error")
                    yield Select([(f.upper(), f) for f in EXPORT_FORMATS], value="m3u", allow_blank=False, id="pl-format")
                    yield Input(placeholder="Output file (optional)", id="pl-output")
                    yield Button("Export", id="pl-export", variant="primary")
                yield DataTable(id="pl-items", cursor_type="row", zebra_stripes=True)
            with TabPane("Scan folder", id="scan"):
                with Horizontal(classes="row"):
                    yield Input(value=self.cfg.music_folder or "", placeholder="Music folder, e.g. ~/Music", id="scan-path")
                    yield Button("Scan", id="scan-btn", variant="primary")
            with TabPane("Import profile", id="import"):
                with Horizontal(classes="row"):
                    yield Input(value="profile.json", placeholder="profile.json", id="import-path")
                    yield Button("Import", id="import-btn", variant="primary")
            with TabPane("Settings & web", id="web"):
                yield Static("", id="web-info")
                with Horizontal(classes="row"):
                    yield Button("Run setup again", id="set-setup")
                    yield Input(value="8000", placeholder="Port", id="web-port")
                    yield Button("Start web app", id="web-toggle", variant="primary")
            for pane in plugins.tui_panes(self.cfg):
                yield pane
        yield Static("", id="log")
        yield Footer()

    def on_mount(self) -> None:
        saved_theme = settings.load_settings().get("theme")
        if saved_theme in self.available_themes:
            self.theme = saved_theme  # watch_theme saves it again, which is harmless
        self.query_one("#recs-table", DataTable).add_columns("ID", "Artist", "Score", "Because you have")
        self.query_one("#library-table", DataTable).add_columns("Artist", "Tracks", "Albums", "Genres")
        self.query_one("#pl-table", DataTable).add_columns("Name", "Source", "Artists", "Created")
        self.query_one("#pl-items", DataTable).add_columns("#", "Artist", "Score", "Owned tracks")
        self._reload()
        self._refresh_web_info()
        if self.force_setup or not settings.load_settings().get("setup_done"):
            self.push_screen(SetupScreen(self.cfg.music_folder or "", self.cfg.lastfm_api_key or ""), self._after_setup)
        elif not self.cfg.lastfm_api_key:
            self._log("No Last.fm key yet: refresh is off. Press s to add one.")
        else:
            self._log(f"Database: {self.cfg.database_path}")

    def on_unmount(self) -> None:
        self._stop_web()

    def watch_theme(self, theme_name: str) -> None:
        """Remember the theme whenever it changes (t, or Ctrl+P then Change theme)."""
        if theme_name in self.available_themes:
            settings.save_settings({"theme": theme_name})

    def _after_setup(self, saved: bool) -> None:
        self.cfg = load_config()
        self.query_one("#scan-path", Input).value = self.cfg.music_folder or ""
        self._reload()
        self._refresh_web_info()
        if saved:
            self._log("Setup saved. Scan your folder in the Scan tab, then press r to refresh.")
        else:
            self._log("Setup skipped. Press s any time to add your folder and key.")

    # --- helpers -----------------------------------------------------------

    def _log(self, message: str) -> None:
        self.query_one("#log", Static).update(message)

    def _reload(self) -> None:
        with db.connection(self.cfg.database_path) as conn:
            recs = db.list_recommendations(conn, self._view)
            library = db.library_artists(conn)
            playlists = db.list_playlists(conn)

        self.query_one("#rec-view", Static).update(
            f"Showing: {self._view}. Press v to switch between new, liked and hidden artists."
        )
        table = self.query_one("#recs-table", DataTable)
        table.clear()
        self._rec_ids = []
        for r in recs:
            self._rec_ids.append(r["id"])
            table.add_row(str(r["id"]), r["name"], f"{r['score']:.2f}", ", ".join(r["reasons"][:4]))

        self._fill_library(library)

        pl = self.query_one("#pl-table", DataTable)
        pl.clear()
        self._playlist_names = []
        for p in playlists:
            self._playlist_names.append(p["name"])
            pl.add_row(p["name"], p["source"], str(p["items"]), p["created_at"])

    def _fill_library(self, library: list[dict] | None = None) -> None:
        if library is None:
            with db.connection(self.cfg.database_path) as conn:
                library = db.library_artists(conn)
        needle = self.query_one("#lib-filter", Input).value.strip().casefold()
        table = self.query_one("#library-table", DataTable)
        table.clear()
        for a in library:
            if needle and needle not in a["name"].casefold():
                continue
            table.add_row(a["name"], str(a["tracks"]), str(len(a["albums"])), ", ".join(a["genres"][:3]))

    def _finish_job(self, message: str) -> None:
        self._reload()
        self._log(message)

    def _selected_playlist(self) -> str | None:
        table = self.query_one("#pl-table", DataTable)
        if not self._playlist_names or table.cursor_row < 0:
            self._log("Pick a playlist in the table first.")
            return None
        return self._playlist_names[table.cursor_row]

    def _refresh_web_info(self) -> None:
        running = self._server is not None
        self.query_one("#web-info", Static).update(
            f"Music folder: {self.cfg.music_folder or 'not set'}\n"
            f"Last.fm key: {masked(self.cfg.lastfm_api_key)}\n"
            f"Database: {self.cfg.database_path}\n"
            f"Web app: {'running at http://127.0.0.1:' + str(self._server.server_port) if running else 'stopped'}"
        )
        self.query_one("#web-toggle", Button).label = "Stop web app" if running else "Start web app"

    # --- recommendations ---------------------------------------------------

    def action_cycle_view(self) -> None:
        self._view = VIEWS[(VIEWS.index(self._view) + 1) % len(VIEWS)]
        self._reload()

    def action_feedback(self, status: str) -> None:
        table = self.query_one("#recs-table", DataTable)
        if not self._rec_ids or table.cursor_row < 0:
            return
        rec_id = self._rec_ids[table.cursor_row]
        with db.connection(self.cfg.database_path) as conn:
            db.set_status(conn, rec_id, status)
        self._reload()
        label = {"new": "moved back to new", "liked": "liked", "dismissed": "hidden"}[status]
        self._log(f"Recommendation {rec_id} {label}.")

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
        except Exception as exc:
            message = f"Refresh failed: {exc}"
        self.call_from_thread(self._finish_job, message)

    def action_setup(self) -> None:
        self.push_screen(SetupScreen(self.cfg.music_folder or "", self.cfg.lastfm_api_key or ""), self._after_setup)

    # --- library, scan, import ---------------------------------------------

    @on(Input.Changed, "#lib-filter")
    def _filter_library(self) -> None:
        self._fill_library()

    @on(Button.Pressed, "#scan-btn")
    def _on_scan(self) -> None:
        self._run_scan(self.query_one("#scan-path", Input).value.strip())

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
        self._run_import(self.query_one("#import-path", Input).value.strip())

    @work(thread=True, exclusive=True, group="import")
    def _run_import(self, path: str) -> None:
        try:
            with db.connection(self.cfg.database_path) as conn:
                counts = service.import_profile(conn, path)
            message = f"Imported {counts['artists']} artists from {path}."
        except Exception as exc:
            message = f"Import failed: {exc}"
        self.call_from_thread(self._finish_job, message)

    # --- playlists ---------------------------------------------------------

    @on(Button.Pressed, "#pl-create")
    def _create_playlist(self) -> None:
        self._create_from("recommendations")

    @on(Button.Pressed, "#pl-create-liked")
    def _create_liked_playlist(self) -> None:
        self._create_from("liked")

    def _create_from(self, source: str) -> None:
        name = self.query_one("#pl-name", Input).value.strip()
        if not name:
            self._log("Type a name for the playlist first.")
            return
        try:
            with db.connection(self.cfg.database_path) as conn:
                result = service.create_recommended_playlist(conn, name, source=source)
            self.query_one("#pl-name", Input).value = ""
            kind = "liked artists" if source == "liked" else "recommended artists"
            self._finish_job(f"Saved playlist {result['name']!r} with {result['items']} {kind}.")
        except Exception as exc:
            self._log(f"Could not create the playlist: {exc}")

    @on(Button.Pressed, "#pl-remove")
    def _remove_playlist(self) -> None:
        name = self._selected_playlist()
        if not name:
            return

        def answer(confirmed: bool) -> None:
            if not confirmed:
                self._log("Kept the playlist.")
                return
            try:
                with db.connection(self.cfg.database_path) as conn:
                    service.remove_playlist(conn, name)
                self.query_one("#pl-items", DataTable).clear()
                self._finish_job(f"Removed playlist {name!r}.")
            except Exception as exc:
                self._log(f"Could not remove the playlist: {exc}")

        self.push_screen(ConfirmScreen(f"Delete the playlist “{name}”? This cannot be undone."), answer)

    @on(Button.Pressed, "#pl-show")
    def _show_playlist(self) -> None:
        name = self._selected_playlist()
        if not name:
            return
        with db.connection(self.cfg.database_path) as conn:
            playlist = db.get_playlist(conn, name)
            owned = {i["key"]: len(db.tracks_for_artist(conn, i["key"])) for i in playlist["items"]}
        table = self.query_one("#pl-items", DataTable)
        table.clear()
        for n, item in enumerate(playlist["items"], start=1):
            table.add_row(str(n), item["name"], "" if item["score"] is None else f"{item['score']:.2f}", str(owned[item["key"]]))
        self._log(f"Playlist {name!r}: {len(playlist['items'])} artists.")

    @on(Button.Pressed, "#pl-export")
    def _export_playlist(self) -> None:
        name = self._selected_playlist()
        if not name:
            return
        fmt = str(self.query_one("#pl-format", Select).value)
        output = self.query_one("#pl-output", Input).value.strip() or f"{name}.{fmt}"
        try:
            with db.connection(self.cfg.database_path) as conn:
                text, stats = service.export_playlist(conn, name, fmt)
            Path(output).expanduser().write_text(text, encoding="utf-8")
            summary = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in stats.items())
            self._log(f"Wrote {Path(output).expanduser()} ({summary}).")
        except Exception as exc:
            self._log(f"Export failed: {exc}")

    # --- settings and web app ----------------------------------------------

    @on(Button.Pressed, "#set-setup")
    def _setup_button(self) -> None:
        self.action_setup()

    @on(Button.Pressed, "#web-toggle")
    def _toggle_web(self) -> None:
        if self._server is not None:
            self._stop_web()
            self._log("Web app stopped.")
            self._refresh_web_info()
            return
        try:
            port = int(self.query_one("#web-port", Input).value.strip() or "8000")
            from werkzeug.serving import make_server

            from . import create_app

            server = make_server("127.0.0.1", port, create_app(self.cfg), threaded=True)
        except Exception as exc:
            self._log(f"Could not start the web app: {exc}")
            return
        self._server = server
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self._log(f"Web app running at http://127.0.0.1:{server.server_port}")
        self._refresh_web_info()

    def _stop_web(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


def run_ui(cfg: Config, force_setup: bool = False) -> None:
    MusicApp(cfg, force_setup=force_setup).run()
