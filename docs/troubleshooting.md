# Troubleshooting

**`hints: command not found`**
Open a new terminal, or add `export PATH="$HOME/.local/bin:$PATH"` to your shell config. Then run
`./install.sh` again if the `hints` file is missing from `~/.local/bin/`.

**`ModuleNotFoundError` or `missing Python package`**
Run `./install.sh` again. It installs the packages into `.venv/`.

**`LASTFM_API_KEY is not set` / "Recommendations are not configured"**
Run `hints setup` and paste your key. Keys are 32 characters, letters and numbers.

**`the library is empty`**
Run `hints scan ~/Music` (use your own folder), or `hints import` with a `profile.json` file.

**`Nothing to base recommendations on yet`**
Your library is empty, and you have no listens yet. Scan your music first.

**Last.fm says it does not know an artist**
Some artists have no entry. They are skipped without an error.

**Reset everything**
Delete `~/.config/hints/settings.json` and `~/.local/share/hints/hints.db`. Then run `hints setup`.
