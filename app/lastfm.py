"""Last.fm API client with a simple rate limit."""

from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger(__name__)

BASE_URL = "https://ws.audioscrobbler.com/2.0/"
ERROR_ARTIST_NOT_FOUND = 6


class LastFMClient:
    def __init__(
        self,
        api_key: str,
        session: requests.Session | None = None,
        min_interval: float = 0.2,  # ~5 requests per second at most
        base_url: str = BASE_URL,
        timeout: float = 10.0,
    ) -> None:
        self.api_key = api_key
        self.session = session or requests.Session()
        self.min_interval = min_interval
        self.base_url = base_url
        self.timeout = timeout
        self._last_call = 0.0

    def _throttle(self) -> None:
        wait = self._last_call + self.min_interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()

    def similar_artists(self, artist: str, limit: int = 30) -> list[dict] | None:
        """Similar artists as [{"name", "match"}], [] if unknown, None on error.

        None means "do not cache, try again later". Errors are logged without the
        request URL, because it contains the API key.
        """
        params = {
            "method": "artist.getsimilar",
            "artist": artist,
            "api_key": self.api_key,
            "format": "json",
            "autocorrect": 1,
            "limit": limit,
        }
        self._throttle()
        try:
            resp = self.session.get(self.base_url, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            log.warning("Last.fm request failed for %r (%s); skipping", artist, type(exc).__name__)
            return None

        if resp.status_code == 429:
            log.warning("Last.fm rate limit hit for %r; skipping", artist)
            return None

        try:
            data = resp.json()
        except ValueError:
            log.warning("Last.fm returned non-JSON for %r; skipping", artist)
            return None

        if "error" in data:
            if data.get("error") == ERROR_ARTIST_NOT_FOUND:
                log.info("Last.fm does not know artist %r", artist)
                return []
            log.warning("Last.fm error %s for %r: %s", data.get("error"), artist, data.get("message"))
            return None

        block = data.get("similarartists", {}).get("artist", [])
        if isinstance(block, dict):
            block = [block]

        results = []
        for item in block:
            name = (item.get("name") or "").strip()
            if not name:
                continue
            try:
                match = float(item.get("match", 0))
            except (TypeError, ValueError):
                match = 0.0
            results.append({"name": name, "match": max(0.0, min(1.0, match))})
        return results
