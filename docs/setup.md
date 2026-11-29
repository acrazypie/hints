# Setup and configuration

## Install

```bash
git clone https://github.com/acrazypie/hints.git
cd hints
./install.sh
```

The installer creates a private Python environment in `.venv/` and a `hints` command in
`~/.local/bin/`. The command runs the code in this folder, so after you pull new changes run
`./install.sh` again only if the installer itself changed. Otherwise the new code is used at once.

Requirements: Python 3.12 or newer. Mac and Linux are supported. On Windows, use WSL.

If `hints` is not found, add this line to `~/.bashrc` (or `~/.zshrc`), then open a new terminal:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

## First run

Run `hints`. The setup screen asks for:

1. **Your music folder**, for example `~/Music`. hints reads the tags of your files and never changes them.
2. **A free Last.fm key**, used for recommendations. Get one at
   [last.fm/api/account/create](https://www.last.fm/api/account/create):
   - Application name: `hints`
   - Application description: `Personal music recommendations`
   - Leave the callback URL and homepage empty, and enter your email.
   - Copy the 32-character **API key** shown on the next page.

   The key is not a password. It gives no access to your Last.fm account.

Both steps can be skipped and changed later with `hints setup`.

## Where things are saved

| What | Where |
|---|---|
| Your folder, key, theme and setup status | `~/.config/hints/settings.json` (readable only by you) |
| The library and recommendations | `~/.local/share/hints/hints.db` |

## Settings priority

When the same setting is set in more than one place, the first one wins:

1. A command-line option, such as `--db`.
2. An environment variable, or a `.env` file in the project folder.
3. The saved settings file.
4. The default.

Environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `LASTFM_API_KEY` | none | Last.fm key. Placeholder values are ignored. |
| `DATABASE_PATH` | `~/.local/share/hints/hints.db` | Database file. |
| `TOP_N` | `50` | Top artists used as starting points for recommendations. |
| `SIMILAR_LIMIT` | `30` | Similar artists requested per starting artist. |
| `HINTS_SETTINGS` | `~/.config/hints/settings.json` | Settings file location. |

## Updating

```bash
cd hints
git pull
```

Run `./install.sh` again if the installer changed, or if you moved the folder.
