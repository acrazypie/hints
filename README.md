# Music Discovery

Recommends artists you don't have yet, based on the music files you own. It reads tags
from your folder, asks Last.fm for similar artists, and ranks them. Everything can be
used from the terminal. The Flask web app is optional.

## Quick start (no technical knowledge needed)

1. Install [Python 3.12 or newer](https://www.python.org/downloads/).
2. Download this folder and open a terminal in it.
3. Run the installer:

   ```bash
   ./install.sh
   ```

4. Open a **new** terminal and run:

   ```bash
   hints
   ```

The first time, hints asks for two things:

- **Your music folder**, for example `~/Music`.
- **A free Last.fm key**, which powers the recommendations. The screen shows the steps:
  go to <https://www.last.fm/api/account/create>, fill in the short form (name it
  `hints`, leave the callback URL and homepage empty) and copy the 32-character key.
  The key is not a password.

You can change these any time with `hints setup`. Settings are kept in
`~/.config/hints/settings.json`, readable only by you.

## Setup (for developers)

Requires Python 3.12 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then edit .env
```

### Last.fm API key

1. Get a key at https://www.last.fm/api/account/create
2. Put it in `.env`: `LASTFM_API_KEY=your_key`

Never commit `.env`. It is listed in `.gitignore`.

The scan and library commands work without a key. Only `refresh` (and the refresh
button) needs one.

## Terminal usage

```bash
hints scan ~/Music          # scan tags -> profile.json, and load it into the database
hints refresh               # rebuild recommendations (calls Last.fm, needs the key)
hints recs                  # list new recommendations with their reasons
hints like 12               # like recommendation #12 (used to boost similar artists)
hints dismiss 7             # never show artist #7 again
hints recs --status liked   # also: dismissed
hints library               # your library, by track count
hints import profile.json   # load a profile.json made elsewhere (replaces the library)
hints ui                    # terminal GUI
```

Add `--db PATH` before the command to use another database file, for example
`hints --db /tmp/test.db recs`.

`scan` without `--no-import` also loads the result into the database, so the next
`refresh` uses it. `profile.json` is still written, so you can copy it to a web app.

### Recommended playlists and export

```bash
hints playlist create Discover          # save your top recommendations as a playlist
hints playlist list
hints playlist show Discover
hints playlist export Discover                          # Discover.m3u
hints playlist export Discover --format csv -o picks.csv
hints playlist export Discover --format json -o picks.json
hints playlist export Discover --replace-from /music/ --replace-to /sdcard/Music/
```

M3U contains only the files you own. Artists you don't own appear as `# not owned:`
comments, so a player ignores them. CSV and JSON list every artist with links to
Spotify, Apple Music and YouTube Music search. Playlists are kept in your database.
Run `hints scan` first, so the track index has file paths.

### Terminal GUI

`hints ui` opens a full-screen interface with these tabs: Recommendations,
Library, Scan folder, Import profile.

| Key | Action                          |
|-----|---------------------------------|
| `r` | refresh recommendations         |
| `l` | like the selected recommendation |
| `d` | dismiss the selected recommendation |
| `q` | quit                            |

Mouse clicks and Tab also work.

## Web app (optional)

Run it locally:

```bash
hints serve                # http://127.0.0.1:8000
```

Or use Docker:

```bash
cp .env.example .env                # set LASTFM_API_KEY
docker compose up --build           # http://localhost:8000
```

In the Docker setup the database lives in the `app-data` volume at `/data/app.db`, so
it survives restarts. The container does not read your music folder. Run `hints scan`
on your computer and upload the resulting `profile.json` on the **Upload profile** page.

Typical flow:

1. `hints scan ~/Music` (creates `profile.json`)
2. Open the web app, go to **Upload profile**, and choose `profile.json`
3. Press **Refresh recommendations**
4. Like or dismiss what you see. Feedback is saved and affects the next refresh.

API endpoints:

| Method | Path                                   | Purpose                              |
|--------|----------------------------------------|--------------------------------------|
| POST   | `/api/profile`                         | upload profile.json (file or JSON body) |
| POST   | `/api/recommendations/refresh`         | rebuild recommendations              |
| GET    | `/api/recommendations`                 | new recommendations, best first      |
| POST   | `/api/recommendations/<id>/like`       | like                                 |
| POST   | `/api/recommendations/<id>/dismiss`    | dismiss                              |

## How recommendations are scored

1. Take your top 50 artists by track count (`TOP_N`).
2. For each, fetch Last.fm similar artists (cached for 30 days).
3. Each candidate you don't own gets `source_weight × match`, where
   `source_weight = log(1 + tracks)`.
4. Candidates suggested by several of your artists rank higher. The reasons are shown.
5. Dismissed artists never come back. Liked ones count as extra sources, weighted at
   the median source weight.
6. The top 100 are kept as `new`.

The scoring lives in `app/recommender.py` as pure functions with no network access.

## Configuration

| Variable          | Default        | Meaning                                          |
|-------------------|----------------|--------------------------------------------------|
| `LASTFM_API_KEY`  | (none)         | required for refresh                             |
| `DATABASE_PATH`   | `/data/app.db` | SQLite file. `.env.example` sets `./data/app.db` for local use |
| `TOP_N`           | `50`           | how many library artists seed the recommendations |
| `SIMILAR_LIMIT`   | `30`           | similar artists requested per source             |

## Project layout

```
hints.py           CLI entry point (installed as the `hints` command)
app/
  config.py          environment / .env loading
  scanner.py         mutagen tag reader
  db.py              SQLite schema and queries (sqlite3)
  lastfm.py          Last.fm client with rate limiting
  recommender.py     pure scoring logic
  service.py         refresh and import use cases shared by CLI, UI and web
  tui.py             Textual terminal GUI
  routes.py          Flask routes (optional)
  templates/, static/
tests/
Dockerfile, docker-compose.yml, requirements*.txt, .env.example
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Known limits

- Last.fm's `artist.getSimilar` is the only data source. Other sources (ListenBrainz,
  WAYL) are out of scope for now.
- Refresh runs synchronously and is rate-limited to about 5 Last.fm calls per second. The
  first run is the slowest, because each uncached artist needs a call. Later runs use the cache.
- No user accounts. The web app has no login, so keep it on your own machine or a private
  network.
