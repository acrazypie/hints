# hints

**Music recommendations from the files you own.** hints reads the tags of your music, asks
Last.fm for artists similar to your favourites, and gives you suggestions, playlists and M3U
exports. It works in a terminal app first. A small web app is optional.

[![Support on Ko-fi](https://img.shields.io/badge/Ko--fi-Support%20me-FF5E5B?style=for-the-badge&logo=kofi&logoColor=white)](https://ko-fi.com/egenesio)
[![egenesio.com](https://img.shields.io/badge/egenesio.com-Visit%20my%20site-1f1d1a?style=for-the-badge)](https://egenesio.com)

## Quick start

You need Python 3.12 or newer, and a free Last.fm account (for the key). Then run:

```bash
git clone https://github.com/acrazypie/hints.git
cd hints
./install.sh
```

Open a **new** terminal, then run:

```bash
hints
```

The first time, hints asks for your music folder and your Last.fm key. The setup screen shows the
steps. After that, the main commands are:

```bash
hints scan ~/Music              # read your music (once, or after you add files)
hints refresh                   # build recommendations from Last.fm
hints recs                      # see them
hints playlist create Discover  # save them as a playlist
hints playlist export Discover  # write Discover.m3u (your owned tracks)
```

If `hints` is not found, see [setup](docs/setup.md).

## Documentation

- [Setup and configuration](docs/setup.md): install, Last.fm key, settings
- [Command reference](docs/commands.md): every command and option
- [Terminal app](docs/terminal-app.md): tabs and keys
- [Playlists and export](docs/playlists.md): M3U, CSV, JSON
- [How recommendations work](docs/recommendations.md)
- [Web app](docs/web-app.md)
- [Troubleshooting](docs/troubleshooting.md)

## Development

```bash
.venv/bin/python -m pip install -r requirements.txt pytest
.venv/bin/python -m pytest
```

Contributions and bug reports are welcome. Please open an issue first for larger changes.

## Support

If hints helps you, you can support the work with a donation or see what else I make:

[![Support on Ko-fi](https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-FF5E5B?style=for-the-badge&logo=kofi&logoColor=white)](https://ko-fi.com/egenesio)
[![egenesio.com](https://img.shields.io/badge/egenesio.com-Visit%20my%20site-1f1d1a?style=for-the-badge)](https://egenesio.com)

## License

GNU General Public License v3.0. See [LICENSE](LICENSE).
