"""
tmdb_client.py — TMDB API client for CineMood

Provides methods for all TMDB endpoints used by the application.
Includes response caching with 10-minute TTL and automatic retry on 429.
"""

import os
import time
import logging
import requests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Image URL helpers
# ---------------------------------------------------------------------------
IMAGE_BASE = "https://image.tmdb.org/t/p/"
POSTER_SIZE = "w500"
PROFILE_SIZE = "w185"
BACKDROP_SIZE = "original"


def poster_url(path):
    """Return full poster URL or None."""
    return f"{IMAGE_BASE}{POSTER_SIZE}{path}" if path else None


def profile_url(path):
    """Return full profile image URL or None."""
    return f"{IMAGE_BASE}{PROFILE_SIZE}{path}" if path else None


def backdrop_url(path):
    """Return full backdrop URL or None."""
    return f"{IMAGE_BASE}{BACKDROP_SIZE}{path}" if path else None


# ---------------------------------------------------------------------------
# Simple TTL cache
# ---------------------------------------------------------------------------
class _TTLCache:
    """Dictionary-backed cache with per-entry TTL."""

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

    def clear(self):
        self._store.clear()

    def __len__(self):
        return len(self._store)


# ---------------------------------------------------------------------------
# TMDB Client
# ---------------------------------------------------------------------------
class TMDBClient:
    """Wrapper around the TMDB v3 REST API."""

    BASE_URL = "https://api.themoviedb.org/3"
    MAX_RETRIES = 1

    def __init__(self, api_key=None, cache_ttl=600):
        self.api_key = api_key or os.getenv("TMDB_API_KEY", "")
        if not self.api_key:
            logger.warning("TMDB_API_KEY is not set — API calls will fail.")
        self._cache = _TTLCache(ttl_seconds=cache_ttl)
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": "CineWood/1.0 (Windows; Python requests)"})

    # ------------------------------------------------------------------
    # Low-level request helper
    # ------------------------------------------------------------------
    def _get(self, endpoint, params=None):
        """Issue a GET request with caching and retry-on-429."""
        params = params or {}
        api_key = self.api_key or os.getenv("TMDB_API_KEY", "")
        params["api_key"] = api_key

        cache_key = f"{endpoint}|{sorted(params.items())}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        url = f"{self.BASE_URL}{endpoint}"

        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                resp = self._session.get(url, params=params, timeout=3.0)
            except requests.RequestException as exc:
                logger.error("TMDB request failed (%s): %s", endpoint, exc)
                # Re-create session on connection abort/reset to avoid stale broken socket pool
                try:
                    self._session.close()
                except Exception:
                    pass
                self._session = requests.Session()
                self._session.headers.update({"User-Agent": "CineWood/1.0 (Windows; Python requests)"})
                if attempt == self.MAX_RETRIES:
                    return {}
                time.sleep(0.5)
                continue

            if resp.status_code == 429:
                retry_after = int(resp.headers.get("Retry-After", 2))
                logger.warning("TMDB 429 — retrying in %ds (attempt %d)", retry_after, attempt)
                time.sleep(retry_after)
                continue

            if resp.status_code != 200:
                logger.error("TMDB %d for %s: %s", resp.status_code, endpoint, resp.text[:200])
                return {}

            data = resp.json()
            self._cache.set(cache_key, data)
            return data

        return {}

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------
    def search_multi(self, query, page=1):
        """Multi-search (movie, TV, person)."""
        return self._get("/search/multi", {"query": query, "page": page})

    # ------------------------------------------------------------------
    # Discover
    # ------------------------------------------------------------------
    def discover_movies(self, **kwargs):
        return self._get("/discover/movie", kwargs)

    def discover_tv(self, **kwargs):
        return self._get("/discover/tv", kwargs)

    # ------------------------------------------------------------------
    # Movie details
    # ------------------------------------------------------------------
    def movie_details(self, movie_id):
        return self._get(f"/movie/{movie_id}")

    def movie_credits(self, movie_id):
        return self._get(f"/movie/{movie_id}/credits")

    def movie_videos(self, movie_id):
        return self._get(f"/movie/{movie_id}/videos")

    def movie_watch_providers(self, movie_id):
        return self._get(f"/movie/{movie_id}/watch/providers")

    def movie_similar(self, movie_id):
        return self._get(f"/movie/{movie_id}/similar")

    def movie_release_dates(self, movie_id):
        return self._get(f"/movie/{movie_id}/release_dates")

    # ------------------------------------------------------------------
    # TV details
    # ------------------------------------------------------------------
    def tv_details(self, tv_id):
        return self._get(f"/tv/{tv_id}")

    def tv_credits(self, tv_id):
        return self._get(f"/tv/{tv_id}/credits")

    def tv_videos(self, tv_id):
        return self._get(f"/tv/{tv_id}/videos")

    def tv_watch_providers(self, tv_id):
        return self._get(f"/tv/{tv_id}/watch/providers")

    def tv_similar(self, tv_id):
        return self._get(f"/tv/{tv_id}/similar")

    def tv_content_ratings(self, tv_id):
        return self._get(f"/tv/{tv_id}/content_ratings")

    # ------------------------------------------------------------------
    # Person
    # ------------------------------------------------------------------
    def person_details(self, person_id):
        return self._get(f"/person/{person_id}")

    def person_combined_credits(self, person_id):
        return self._get(f"/person/{person_id}/combined_credits")

    # ------------------------------------------------------------------
    # Trending / Popular
    # ------------------------------------------------------------------
    def trending(self, media_type="movie", time_window="week"):
        return self._get(f"/trending/{media_type}/{time_window}")

    def popular_movies(self, page=1):
        return self._get("/movie/popular", {"page": page})
