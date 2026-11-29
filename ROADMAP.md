# Hints roadmap

## Correction

Earlier I called WAYL a Spotify "now playing" overlay. That was wrong. WAYL
(`/home/elisa/dev/wayl`) is your own self-hosted music log (GPL-3.0). It connects to
Plex and Navidrome, imports play history, marks songs you own, has a Docker worker,
JWT auth for other clients, and a read-only sharing protocol. Most of what hints
planned to build already exists there.

## Where the two projects overlap

| Need                          | WAYL today                                             | Hints today                    |
|-------------------------------|--------------------------------------------------------|--------------------------------|
| Library source                | Plex / Navidrome sync (`ServerTrack`, with MBIDs)      | Tag scan of files (`profile.json`) |
| Taste signal                  | Real listens per user (`ListeningHistory`)             | Track counts only              |
| Owned vs not owned            | Matching by title/artist or MBID (`matching.py`)       | Name match only                |
| Schedule / background work    | `app/worker.py` with intervals                         | None (manual refresh)          |
| Accounts, multi-user          | Email/password, sessions, JWT, per-user data           | Single database, no login      |
| Mobile-app API                | `/api/v1` with bearer tokens                           | None                           |
| Docker                        | `docker-compose.yml` (web + worker)                    | Dockerfile, untested           |
| Sharing                       | Signed share links between instances                   | None                           |

## Recommendation: build recommendations inside WAYL

Keep hints as a small offline tool. Put the recommendation engine into WAYL.

Why:
- WAYL already has the data a recommender needs, per user: listens, library, MBIDs.
  Weighting by real play counts is better than weighting by track counts.
- A second Docker stack, second database and second login would duplicate all of this.
- WAYL's API and worker already fit the planned mobile app and the daily refresh.

What stays in hints: the file-tag scanner and CLI, for people who have no media server
or who want to copy playlists to a DAP. The scoring code (`app/recommender.py`) is pure
and can be copied into WAYL. Its tests carry over.

## Plan for WAYL

**1. Recommendation service (`app/services/recommend.py`)**
- Sources: the user's top artists by listens, plus library artists for people without
  listens. Weight = log(1 + listens) for listens, log(1 + tracks) otherwise.
- Similar artists from Last.fm `artist.getSimilar` (documented, needs a free key). Cache
  for 30 days. ListenBrainz's labs similar-artists endpoint is undocumented and may change,
  so it is only an optional fallback.
- Keep the v1 rules: skip library and dismissed artists; liked artists become extra
  sources with the median weight; keep the top 100 as new.

**2. Data model (per user, since WAYL is multi-user)**
- `recommendation`: user_id, artist key, name, score, reasons (JSON), status
  (`new` | `liked` | `dismissed` | `disliked`), created_at. Unique on (user_id, key).
- `similar_cache`: source key, similar artist, match, fetched_at. Shared across users.
- Migration for each change, per WAYL's `AGENTS.md`.

**3. API (`/api/v1/recommendations`)**
- `GET` list new, `POST /refresh`, `POST /<id>/like|dislike|dismiss`, `GET /<id>`.
- Every route uses `@auth_required` and checks ownership (WAYL rule 1).
- Tests use fake Last.fm responses (WAYL's `conftest.py` pattern).

**4. Worker**
- A daily `recommend` job in `app/worker.py`, alongside library and listen sync.

**5. Web UI**
- A Recommendations page with like/dislike/dismiss and "because you listen to X".
- Onboarding (genre picks, swipe through owned artists) comes after the page works.

**6. Playlist export**
- Playlists of owned songs, as M3U or JSPF, using the existing sharing format.
- M3U needs file paths. `ServerTrack` does not store them yet. Add a `path` column, filled
  from Subsonic `getSong` (`path`) or Plex `Media.Part.file`. This is a migration.
- Non-owned artists go in as search links (Spotify, Apple Music, YouTube Music).

## Mobile app

WAYL's `/api/v1` with bearer tokens is already a good base. Start with a PWA from WAYL's
frontend (no build step, so it's quick). Go native later if you need offline use.

Swipe mapping (unchanged):
- Right: like. Left: dismiss (never shown again). Up: dislike (stronger: the artist is
  excluded and its similar artists are down-weighted).

## What stays in hints (CLI and offline)

- `hints scan` writes `profile.json` and loads the local database, for file-only libraries.
- `hints recs`, `like`, `dismiss`, `refresh`, `ui` keep working as they do now.
- Planned: `hints export --format m3u|csv|json` and `--json` output.
- No Docker server for hints. If you want it on the server, run it as WAYL.

## Open questions for you

1. Build recommendations into WAYL (recommended), or keep hints as a separate app?
2. Are you OK with a Last.fm API key for similar artists? (It's free; WAYL currently uses
   none.)
3. hints has no LICENSE file. If its code goes into WAYL, it becomes part of a GPL-3
   project. Is that fine?

## Suggested order

1. WAYL: `recommend` service + tests, with a fake Last.fm client.
2. WAYL: recommendations API and worker job.
3. WAYL: Recommendations page.
4. WAYL: `path` on `ServerTrack`, then M3U export.
5. WAYL: onboarding and swipe UI (PWA).
6. Hints: `export` and `--json` for offline users.
