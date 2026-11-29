# Web app

hints includes a small web app for your browser, on your own computer.

```bash
hints serve
```

Then open <http://127.0.0.1:8000>. Use `--port` to pick another port.

The web app shows your recommendations with Like and Hide buttons, and has an upload page for a
`profile.json` made by `hints scan`.

Only your computer can reach the server by default (`127.0.0.1`). Don't expose it to the internet:
the web app has no login.

The terminal app can also start and stop the web app: open the **Settings & web** tab.

## Docker (experimental)

The repository has a `Dockerfile` and `docker-compose.yml`. They run the web app with gunicorn. They
haven't been tested on every system, so treat them as a starting point.
