# Playlists and export

A playlist holds the top recommended artists at the time you create it. It doesn't change when your
recommendations change.

```bash
hints playlist create Discover --limit 25
hints playlist create Loved --from liked
hints playlist list
hints playlist show Discover
hints playlist export Discover --format m3u
hints playlist remove Loved
```

`--from liked` makes a playlist of only the artists you liked. `remove` deletes the playlist and
its artists, and asks before it does.

## Export formats

| Format | What it contains |
|---|---|
| `m3u` | The tracks you **own** (from `hints scan`). Artists you don't own are written as `# not owned:` comments, which players ignore. |
| `csv` | Every artist, with its score, how many tracks you own, and search links for Spotify, Apple Music and YouTube Music. |
| `json` | The same as CSV, in JSON, with the tracks you own for each artist. |

Without `-o`, the file is saved as `NAME.FORMAT` in the current folder.

## M3U and other devices

M3U files store file paths. A phone or player may mount your music in a different place. Rewrite the
start of each path:

```bash
hints playlist export Discover --format m3u \
  --replace-from /home/you/Music/ --replace-to /storage/emulated/0/Music/
```

Run `hints scan` before exporting M3U. It records where each of your files is.
