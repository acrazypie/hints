# Command reference

Run `hints <command> --help` for the same details in the terminal.
Running `hints` with no command opens the terminal app.

| Command | What it does |
|---|---|
| `hints` | Open the terminal app. The default. |
| `hints setup` | Set your music folder and Last.fm key again. |
| `hints scan [FOLDER]` | Read the tags of your music, write `profile.json`, and load the library. Uses the saved folder if you don't pass one. |
| `hints import [FILE]` | Load a `profile.json` into the database. Replaces the library. Default file: `profile.json`. |
| `hints library [--limit N] [--json]` | List the artists in your library, most tracks first. `--json` prints a JSON array. |
| `hints refresh` | Rebuild your recommendations from Last.fm. Needs a key. |
| `hints recs [--status new\|liked\|dismissed] [--limit N] [--json]` | List recommendations. Default status: `new`. `--json` prints a JSON array. |
| `hints like ID` | Mark a recommendation as liked. |
| `hints dismiss ID` | Hide a recommendation. It won't be suggested again. |
| `hints playlist create NAME [--from recommendations\|liked] [--limit N]` | Save a playlist. `recommendations` (default) uses your top new or liked suggestions; `liked` uses only the artists you liked. Default limit: 25. |
| `hints playlist list [--json]` | List saved playlists. |
| `hints playlist remove NAME [--yes]` | Delete a saved playlist. Asks first, unless you pass `--yes`. |
| `hints playlist show NAME [--json]` | Show the artists in a playlist, and how many of their tracks you own. |
| `hints export NAME [--format m3u\|csv\|json] [-o FILE]` | Write a saved playlist to a file. Same as `hints playlist export`. See [playlists](playlists.md). |
| `hints playlist export NAME [--format m3u\|csv\|json] [-o FILE]` | Write a playlist to a file. See [playlists](playlists.md). |
| `hints serve [--host H] [--port P]` | Run the web app. Default: `127.0.0.1:8000`. See [web app](web-app.md). |

## JSON output

`library`, `recs`, `playlist list` and `playlist show` take `--json`. Each prints a JSON array, so
you can pipe the result into other tools:

```bash
hints recs --json | python3 -m json.tool
```

## Global option

`--db PATH` uses a different database file for one command, for example:

```bash
hints --db ~/test.db recs
```

## Where IDs come from

`hints recs` shows an `ID` column. Use it with `like` and `dismiss`.
