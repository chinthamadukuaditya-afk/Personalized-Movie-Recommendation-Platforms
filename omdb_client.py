"""
omdb_client.py — OMDb API client for CineMood

Fetches IMDb ratings by imdb_id. Includes response caching.
"""

import os
import time
import logging
import requests

logger = logging.getLogger(__name__)


class _TTLCache:
    """Simple dict-backed cache with per-entry TTL."""

    def __init__(self, ttl_seconds=600):
        self._store = {}
        self._ttl = ttl_seconds

    def get(self, key):
        entry = self._store.get(key)
        if entry is None:
            return None
        value, ts = entry
        if time.time() - ts > self._ttl:
            del self._store[key]
            return None
        return value

    def set(self, key, value):
        self._store[key] = (value, time.time())


class OMDbClient:
    """Wrapper around the OMDb API."""

    BASE_URL = "http://www.omdbapi.com/"

    def __init__(self, api_key=None, cache_ttl=3600):
        self.api_key = api_key or os.getenv("OMDB_API_KEY", "")
        if not self.api_key:
            logger.warning("OMDB_API_KEY is not set — IMDb ratings will be unavailable.")
        self._cache = _TTLCache(ttl_seconds=cache_ttl)
        self._session = requests.Session()

    def get_imdb_rating(self, imdb_id):
        """
        Fetch the IMDb rating for a given imdb_id (e.g. 'tt1234567').

        Returns a dict with keys: imdb_rating, imdb_votes, metascore, rated,
        awards, box_office — or an empty dict on error.
        """
        api_key = self.api_key or os.getenv("OMDB_API_KEY", "")
        if not imdb_id or not api_key or "your_" in api_key.lower():
            return {}

        cached = self._cache.get(imdb_id)
        if cached is not None:
            return cached

        try:
            resp = self._session.get(
                self.BASE_URL,
                params={"apikey": api_key, "i": imdb_id},
                timeout=10,
            )
        except requests.RequestException as exc:
            logger.error("OMDb request failed for %s: %s", imdb_id, exc)
            return {}

        if resp.status_code != 200:
            logger.error("OMDb %d for %s: %s", resp.status_code, imdb_id, resp.text[:200])
            return {}

        data = resp.json()

        if data.get("Response") == "False":
            logger.warning("OMDb: %s — %s", imdb_id, data.get("Error", "Unknown error"))
            result = {}
        else:
            result = {
                "imdb_rating": data.get("imdbRating", "N/A"),
                "imdb_votes": data.get("imdbVotes", "N/A"),
                "metascore": data.get("Metascore", "N/A"),
                "rated": data.get("Rated", "N/A"),
                "awards": data.get("Awards", "N/A"),
                "box_office": data.get("BoxOffice", "N/A"),
            }

        self._cache.set(imdb_id, result)
        return result
