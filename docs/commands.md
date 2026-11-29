# Command reference

Run `hints <command> --help` for the same details in the terminal.
Running `hints` with no command opens the terminal app.

| Command | What it does |
|---|---|
| `hints` | Open the terminal app. The default. |
| `hints setup` | Set your music folder and Last.fm key again. |
| `hints scan [FOLDER]` | Read the tags of your music, write `profile.json`, and load the library. Uses the saved folder if you don't pass one. |
| `hints import [FILE]` | Load a `profile.json` into the database. Replaces the library. Default file: `profile.json`. |
| `hints library [--limit N]` | List the artists in your library, most tracks first. |
| `hints refresh` | Rebuild your recommendations from Last.fm. Needs a key. |
| `hints recs [--status new\|liked\|dismissed] [--limit N]` | List recommendations. Default status: `new`. |
| `hints like ID` | Mark a recommendation as liked. |
| `hints dismiss ID` | Hide a recommendation. It won't be suggested again. |
| `hints playlist create NAME [--from recommendations\|liked] [--limit N]` | Save a playlist. `recommendations` (default) uses your top new or liked suggestions; `liked` uses only the artists you liked. Default limit: 25. |
| `hints playlist list` | List saved playlists. |
| `hints playlist remove NAME [--yes]` | Delete a saved playlist. Asks first, unless you pass `--yes`. |
| `hints playlist show NAME` | Show the artists in a playlist, and how many of their tracks you own. |
| `hints playlist export NAME [--format m3u\|csv\|json] [-o FILE]` | Write a playlist to a file. See [playlists](playlists.md). |
| `hints serve [--host H] [--port P]` | Run the web app. Default: `127.0.0.1:8000`. See [web app](web-app.md). |

## Global option

`--db PATH` uses a different database file for one command, for example:

```bash
hints --db ~/test.db recs
```

## Where IDs come from

`hints recs` shows an `ID` column. Use it with `like` and `dismiss`.
