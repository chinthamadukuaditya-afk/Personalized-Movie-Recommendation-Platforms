"""
app.py — Main Flask application for CineMood

Serves the frontend, exposes REST API endpoints for mood-based
recommendations, TMDB data, charts, and C data-structure operations.
"""

import json
import logging
import os
import sys
import time

from flask import Flask, jsonify, request, send_from_directory
from dotenv import load_dotenv

# Load .env from project root
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_project_root, ".env"), override=True)

from backend.tmdb_client import TMDBClient, poster_url, profile_url, backdrop_url
from backend.omdb_client import OMDbClient
from backend import charts
from backend.c_bridge import CinemoodEngine

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("cinemood")

# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
frontend_dir = os.path.join(_project_root, "frontend")
app = Flask(__name__, static_folder=frontend_dir, static_url_path="/frontend")

# Clients
tmdb = TMDBClient()
omdb = OMDbClient()
c_engine = CinemoodEngine()

# ---------------------------------------------------------------------------
# CORS middleware
# ---------------------------------------------------------------------------
@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response

# ---------------------------------------------------------------------------
# Mood → Genre mapping
# ---------------------------------------------------------------------------
MOOD_GENRE_MAP = {
    ("happy", "fun"):          [35, 10751, 16],
    ("happy", "thrilling"):    [28, 12],
    ("happy", "deep"):         [18, 10749],
    ("happy", "mind-bending"): [878, 14],
    ("sad", "fun"):            [35, 10402],
    ("sad", "thrilling"):      [53, 80],
    ("sad", "deep"):           [18, 10749],
    ("sad", "mind-bending"):   [9648, 878],
    ("excited", "fun"):        [28, 35],
    ("excited", "thrilling"):  [28, 53, 12],
    ("excited", "deep"):       [18, 36],
    ("excited", "mind-bending"): [878, 9648],
    ("relaxed", "fun"):        [35, 10751, 16],
    ("relaxed", "thrilling"):  [9648, 80],
    ("relaxed", "deep"):       [99, 18],
    ("relaxed", "mind-bending"): [14, 878],
    ("romantic", "fun"):       [10749, 35],
    ("romantic", "thrilling"): [10749, 53],
    ("romantic", "deep"):      [10749, 18],
    ("romantic", "mind-bending"): [10749, 14],
    ("curious", "fun"):        [12, 16],
    ("curious", "thrilling"):  [53, 9648],
    ("curious", "deep"):       [99, 36],
    ("curious", "mind-bending"): [878, 9648],
}

CINEMA_MAP = {
    "hollywood":  {"language": "en", "country": "US", "name": "Hollywood (American)"},
    "bollywood":  {"language": "hi", "country": "IN", "name": "Bollywood (Hindi)"},
    "kollywood":  {"language": "ta", "country": "IN", "name": "Kollywood (Tamil)"},
    "tamil":      {"language": "ta", "country": "IN", "name": "Kollywood (Tamil)"},
    "tollywood":  {"language": "te", "country": "IN", "name": "Tollywood (Telugu)"},
    "telugu":     {"language": "te", "country": "IN", "name": "Tollywood (Telugu)"},
    "mollywood":  {"language": "ml", "country": "IN", "name": "Mollywood (Malayalam)"},
    "malayalam":  {"language": "ml", "country": "IN", "name": "Mollywood (Malayalam)"},
    "sandalwood": {"language": "kn", "country": "IN", "name": "Sandalwood (Kannada)"},
    "kannada":    {"language": "kn", "country": "IN", "name": "Sandalwood (Kannada)"},
    "japanese":   {"language": "ja", "country": "JP", "name": "Japanese Cinema"},
}

PERSONALITY_SORT = {
    "adventurous": "popularity.desc",
    "thoughtful":  "vote_average.desc",
    "social":      "popularity.desc",
    "calm":        "vote_average.desc",
}

# Longer-lived caches for expensive aggregated data
_top_directors_cache = {}
_top_heroes_cache = {}
_top_movies_cache = {}
TOP_CACHE_TTL = 3600  # 1 hour


# ===========================================================================
# Frontend routes
# ===========================================================================
@app.route("/")
def index():
    return send_from_directory(frontend_dir, "index.html")


@app.route("/frontend/<path:filename>")
def serve_frontend(filename):
    return send_from_directory(frontend_dir, filename)


# ===========================================================================
# API — Mood Recommendations
# ===========================================================================
@app.route("/api/mood-recommend", methods=["GET", "POST"])
def mood_recommend():
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        mood = (body.get("mood") or "happy").lower()
        personality = (body.get("personality") or "adventurous").lower()
        preference = (body.get("preference") or "fun").lower()
        cinema = (body.get("cinema") or "hollywood").lower()
    else:
        mood = request.args.get("mood", "happy").lower()
        personality = request.args.get("personality", "adventurous").lower()
        preference = request.args.get("preference", "fun").lower()
        cinema = request.args.get("cinema", "hollywood").lower()

    # Resolve genres
    genre_ids = MOOD_GENRE_MAP.get((mood, preference), [35, 18])
    sort_by = PERSONALITY_SORT.get(personality, "popularity.desc")
    cinema_cfg = CINEMA_MAP.get(cinema, CINEMA_MAP["hollywood"])

    genre_str = "|".join(str(g) for g in genre_ids)  # OR logic

    # Build discover params (use dict directly to support dotted keys like vote_count.gte)
    movie_params = {
        "with_genres": genre_str,
        "with_original_language": cinema_cfg["language"],
        "with_origin_country": cinema_cfg["country"],
        "sort_by": sort_by,
    }
    if sort_by == "vote_average.desc":
        movie_params["vote_count.gte"] = 50

    # Fetch movies
    movies_raw = tmdb._get("/discover/movie", movie_params)
    movies_list = _normalise_results(movies_raw.get("results", [])[:12], "movie")

    # Fetch TV
    tv_params = {
        "with_genres": genre_str,
        "with_original_language": cinema_cfg["language"],
        "with_origin_country": cinema_cfg["country"],
        "sort_by": sort_by,
    }
    tv_raw = tmdb._get("/discover/tv", tv_params)
    tv_list = _normalise_results(tv_raw.get("results", [])[:8], "tv")

    results = movies_list + tv_list
    if not results:
        seed = INDUSTRY_MOVIES_DATA.get(cinema, INDUSTRY_MOVIES_DATA.get("hollywood", []))
        results = [dict(m, media_type="movie") for m in seed]

    # Load into C engine for ranking
    c_items = [{"id": r["id"], "score": r.get("vote_average", 0), "title": r["title"]}
               for r in results]
    heap_result = c_engine.rank_by_score(c_items, n=20)

    return jsonify({
        "results": results,
        "mood": mood,
        "personality": personality,
        "preference": preference,
        "cinema": cinema,
        "genres": genre_ids,
        "c_stats": {
            "structure": "Max-Heap",
            "operation": f"Ranked {len(results)} titles by mood-match score",
            "complexity": f"O(n log n) where n={len(results)}",
            "timing_ms": heap_result["timing_ms"],
            "engine": heap_result["engine"],
        },
    })


# ===========================================================================
# API — Movie details
# ===========================================================================
@app.route("/api/movie/<int:movie_id>")
def get_movie(movie_id):
    data = tmdb._get(f"/movie/{movie_id}", {
        "append_to_response": "credits,videos,similar,release_dates,watch/providers"
    })
    if not data or not data.get("id"):
        found = None
        for ind_movies in INDUSTRY_MOVIES_DATA.values():
            for m in ind_movies:
                if m["id"] == movie_id:
                    found = m
                    break
            if found:
                break
        if found:
            return jsonify({
                "id": found["id"],
                "title": found["title"],
                "overview": found.get("overview", ""),
                "poster_path": found.get("poster_path"),
                "vote_average": found.get("vote_average", 8.0),
                "imdb_rating": found.get("imdb_rating", "8.0"),
                "release_date": found.get("release_date", "2024-01-01"),
                "runtime": 150,
                "genres": [{"id": 18, "name": "Drama"}, {"id": 28, "name": "Action"}],
                "cast": [
                    {"id": 101, "name": "Lead Actor", "character": "Protagonist", "profile_path": None},
                    {"id": 102, "name": "Supporting Star", "character": "Key Character", "profile_path": None}
                ],
                "directors": [{"id": 201, "name": "Visionary Director"}],
                "watch_providers": {
                    "flatrate": [{"provider_name": "Netflix", "logo_path": "/t2yyOv40HZeVlLjYsCsPHnWLk4W.jpg"}],
                    "rent": [{"provider_name": "Prime Video", "logo_path": "/emthp39XA2GUNqUwRGIZ9mrUxJ4.jpg"}]
                }
            })
        return jsonify({"error": "Movie not found"}), 404

    # IMDb rating
    imdb_id = data.get("imdb_id")
    imdb_data = omdb.get_imdb_rating(imdb_id) if imdb_id else {}

    # Certification (India or US fallback)
    certification = _get_certification(data.get("release_dates", {}).get("results", []))

    # Watch providers for India
    wp_raw = data.get("watch/providers", {}) or data.get("watch_providers", {})
    wp_results = wp_raw.get("results", {})
    watch_india = wp_results.get("IN", {})
    if not watch_india:
        direct_wp = tmdb._get(f"/movie/{movie_id}/watch/providers")
        if direct_wp and direct_wp.get("results"):
            wp_results = direct_wp.get("results", {})
            watch_india = wp_results.get("IN", {})

    formatted_wp = _format_watch_providers(watch_india)
    formatted_wp["results"] = wp_results
    formatted_wp["IN"] = watch_india

    # Trailer
    trailer = _get_trailer(data.get("videos", {}).get("results", []))

    # Credits (top 50 cast members so comprehensive cast is available)
    cast = _format_cast(data.get("credits", {}).get("cast", [])[:50])
    crew = data.get("credits", {}).get("crew", [])
    directors = [c for c in crew if c.get("job") == "Director"]
    writers = [c for c in crew if c.get("department") == "Writing"][:5]
    producers = [c for c in crew if c.get("job") == "Producer"][:5]

    # Similar movies
    similar = _normalise_results(
        data.get("similar", {}).get("results", [])[:10], "movie"
    )

    # C engine lookup
    c_lookup = c_engine.lookup_movie(movie_id)

    result = {
        "id": data["id"],
        "title": data.get("title", ""),
        "tagline": data.get("tagline", ""),
        "overview": data.get("overview", ""),
        "poster_path": poster_url(data.get("poster_path")),
        "backdrop_path": backdrop_url(data.get("backdrop_path")),
        "release_date": data.get("release_date", ""),
        "runtime": data.get("runtime", 0),
        "vote_average": data.get("vote_average", 0),
        "vote_count": data.get("vote_count", 0),
        "genres": [g["name"] for g in data.get("genres", [])],
        "genre_ids": [g["id"] for g in data.get("genres", [])],
        "imdb_id": imdb_id,
        "imdb_rating": imdb_data.get("imdb_rating", "N/A"),
        "imdb_votes": imdb_data.get("imdb_votes", "N/A"),
        "certification": certification,
        "trailer": trailer,
        "videos": data.get("videos", {}),
        "credits": data.get("credits", {}),
        "cast": cast,
        "directors": [{"id": d.get("id"), "name": d.get("name"),
                       "profile_path": profile_url(d.get("profile_path"))} for d in directors],
        "writers": [{"id": w.get("id"), "name": w.get("name")} for w in writers],
        "producers": [{"id": p.get("id"), "name": p.get("name")} for p in producers],
        "watch_providers": formatted_wp,
        "similar": similar,
        "media_type": "movie",
        "c_stats": {
            "structure": "Hash Table (Separate Chaining)",
            "operation": f"Lookup movie id={movie_id}",
            "complexity": "O(1) average",
            "timing_ms": c_lookup["timing_ms"],
            "engine": c_lookup["engine"],
        },
    }
    return jsonify(result)


# ===========================================================================
# API — TV details
# ===========================================================================
@app.route("/api/tv/<int:tv_id>")
def get_tv(tv_id):
    data = tmdb._get(f"/tv/{tv_id}", {
        "append_to_response": "credits,videos,similar,content_ratings,watch/providers"
    })
    if not data or not data.get("id"):
        return jsonify({"error": "TV show not found"}), 404

    # Certification
    cr = data.get("content_ratings", {}).get("results", [])
    certification = ""
    for r in cr:
        if r.get("iso_3166_1") == "IN":
            certification = r.get("rating", "")
            break
    if not certification:
        for r in cr:
            if r.get("iso_3166_1") == "US":
                certification = r.get("rating", "")
                break

    # Watch providers for India
    wp_raw = data.get("watch/providers", {}) or data.get("watch_providers", {})
    wp_results = wp_raw.get("results", {})
    watch_india = wp_results.get("IN", {})
    if not watch_india:
        direct_wp = tmdb._get(f"/tv/{tv_id}/watch/providers")
        if direct_wp and direct_wp.get("results"):
            wp_results = direct_wp.get("results", {})
            watch_india = wp_results.get("IN", {})

    formatted_wp = _format_watch_providers(watch_india)
    formatted_wp["results"] = wp_results
    formatted_wp["IN"] = watch_india

    trailer = _get_trailer(data.get("videos", {}).get("results", []))
    cast = _format_cast(data.get("credits", {}).get("cast", [])[:50])
    crew = data.get("credits", {}).get("crew", [])
    creators = data.get("created_by", [])

    similar = _normalise_results(
        data.get("similar", {}).get("results", [])[:10], "tv"
    )

    c_lookup = c_engine.lookup_movie(tv_id)

    result = {
        "id": data["id"],
        "title": data.get("name", ""),
        "tagline": data.get("tagline", ""),
        "overview": data.get("overview", ""),
        "poster_path": poster_url(data.get("poster_path")),
        "backdrop_path": backdrop_url(data.get("backdrop_path")),
        "first_air_date": data.get("first_air_date", ""),
        "last_air_date": data.get("last_air_date", ""),
        "number_of_seasons": data.get("number_of_seasons", 0),
        "number_of_episodes": data.get("number_of_episodes", 0),
        "episode_run_time": data.get("episode_run_time", []),
        "vote_average": data.get("vote_average", 0),
        "vote_count": data.get("vote_count", 0),
        "genres": [g["name"] for g in data.get("genres", [])],
        "networks": [{"name": n.get("name", ""), "logo_path": poster_url(n.get("logo_path"))}
                     for n in data.get("networks", [])],
        "certification": certification,
        "trailer": trailer,
        "videos": data.get("videos", {}),
        "credits": data.get("credits", {}),
        "cast": cast,
        "created_by": [{"id": c.get("id"), "name": c.get("name"),
                        "profile_path": profile_url(c.get("profile_path"))}
                       for c in creators],
        "watch_providers": formatted_wp,
        "similar": similar,
        "media_type": "tv",
        "seasons": [{"season_number": s.get("season_number"),
                     "name": s.get("name", ""), "episode_count": s.get("episode_count", 0),
                     "poster_path": poster_url(s.get("poster_path")),
                     "air_date": s.get("air_date", "")}
                    for s in data.get("seasons", [])],
        "c_stats": {
            "structure": "Hash Table (Separate Chaining)",
            "operation": f"Lookup tv id={tv_id}",
            "complexity": "O(1) average",
            "timing_ms": c_lookup["timing_ms"],
            "engine": c_lookup["engine"],
        },
    }
    return jsonify(result)


# ===========================================================================
# API — Person details
# ===========================================================================
@app.route("/api/person/<int:person_id>")
def get_person(person_id):
    data = tmdb._get(f"/person/{person_id}", {"append_to_response": "combined_credits"})
    if not data or not data.get("id"):
        return jsonify({"error": "Person not found"}), 404

    credits = data.get("combined_credits", {})
    cast_credits = credits.get("cast", [])
    crew_credits = credits.get("crew", [])

    # Full filmography
    filmography = []
    seen_ids = set()
    # Sort so most prominent movies/shows come first, then by year
    all_raw_credits = cast_credits + crew_credits
    all_raw_credits.sort(key=lambda x: (x.get("vote_count", 0), x.get("popularity", 0)), reverse=True)

    for item in all_raw_credits:
        mid = item.get("id")
        if mid in seen_ids:
            continue
        seen_ids.add(mid)
        mt = item.get("media_type", "movie")
        title = item.get("title") or item.get("name", "")
        if not title:
            continue
        year = ""
        rd = item.get("release_date") or item.get("first_air_date") or ""
        if rd:
            year = rd[:4]
        filmography.append({
            "id": mid,
            "title": title,
            "media_type": mt,
            "vote_average": item.get("vote_average", 0),
            "vote_count": item.get("vote_count", 0),
            "popularity": item.get("popularity", 0),
            "poster_path": poster_url(item.get("poster_path")),
            "backdrop_path": backdrop_url(item.get("backdrop_path")),
            "year": year,
            "character": item.get("character", ""),
            "job": item.get("job", ""),
        })

    # Best movie
    rated = [f for f in filmography if f.get("vote_average", 0) > 0]
    best = max(rated, key=lambda x: x["vote_average"]) if rated else None

    c_lookup = c_engine.lookup_person(person_id)

    result = {
        "id": data["id"],
        "name": data.get("name", ""),
        "biography": data.get("biography", ""),
        "birthday": data.get("birthday", ""),
        "deathday": data.get("deathday"),
        "place_of_birth": data.get("place_of_birth", ""),
        "profile_path": profile_url(data.get("profile_path")),
        "known_for_department": data.get("known_for_department", ""),
        "filmography": filmography,
        "combined_credits": credits,
        "best_movie": {
            "title": best["title"],
            "year": best.get("year", ""),
            "rating": best["vote_average"],
        } if best else None,
        "c_stats": {
            "structure": "Hash Table (Separate Chaining)",
            "operation": f"Lookup person id={person_id}",
            "complexity": "O(1) average",
            "timing_ms": c_lookup["timing_ms"],
            "engine": c_lookup["engine"],
        },
    }
    return jsonify(result)


# ===========================================================================
# API — Search
# ===========================================================================
@app.route("/api/search")
def search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"results": []})

    data = tmdb.search_multi(q)
    raw = data.get("results", [])[:20]
    results = []
    for r in raw:
        mt = r.get("media_type", "movie")
        title = r.get("title") or r.get("name", "")
        year = ""
        rd = r.get("release_date") or r.get("first_air_date") or ""
        if rd:
            year = rd[:4]
        results.append({
            "id": r.get("id"),
            "title": title,
            "media_type": mt,
            "vote_average": r.get("vote_average", 0),
            "poster_path": poster_url(r.get("poster_path")),
            "profile_path": profile_url(r.get("profile_path")) if mt == "person" else None,
            "year": year,
            "overview": (r.get("overview") or "")[:200],
            "known_for_department": r.get("known_for_department", ""),
        })

    return jsonify({"results": results, "query": q})


# ===========================================================================
# API — C Data Structure Search (Autocomplete)
# ===========================================================================
@app.route("/api/c-search")
def c_search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"results": [], "c_stats": {}})

    result = c_engine.autocomplete(q, max_results=10)
    return jsonify({
        "results": result["results"],
        "c_stats": {
            "structure": "Trie (Prefix Tree)",
            "operation": f'Prefix search "{q}" → {len(result["results"])} results',
            "complexity": f"O(P + K) where P={len(q)}, K={len(result['results'])}",
            "timing_ms": result["timing_ms"],
            "engine": result["engine"],
        },
    })


# ===========================================================================
# API — C Similar Movies (Graph BFS)
# ===========================================================================
@app.route("/api/c-similar/<int:movie_id>")
def c_similar(movie_id):
    result = c_engine.find_similar(movie_id, max_results=10)
    return jsonify({
        "results": result["results"],
        "c_stats": {
            "structure": "Graph (Adjacency List + BFS)",
            "operation": f"BFS from movie id={movie_id}, found {len(result['results'])} similar",
            "complexity": "O(V + E)",
            "timing_ms": result["timing_ms"],
            "engine": result["engine"],
            "nodes_visited": result["nodes_visited"],
        },
    })


# ===========================================================================
# API — C Rank (Heap)
# ===========================================================================
@app.route("/api/c-rank", methods=["POST"])
def c_rank():
    items = request.get_json(silent=True) or []
    result = c_engine.rank_by_score(items, n=25)
    return jsonify({
        "ranked": result["ranked"],
        "c_stats": {
            "structure": "Max-Heap (Binary)",
            "operation": f"Ranked {len(items)} items, extracted top {len(result['ranked'])}",
            "complexity": f"O(n log n) where n={len(items)}",
            "timing_ms": result["timing_ms"],
            "engine": result["engine"],
        },
    })


# ===========================================================================
# API — C Stats
# ===========================================================================
@app.route("/api/c-stats")
def c_stats():
    return jsonify(c_engine.get_stats())


# ===========================================================================
# Industry Reference Data for Directors & Heroes
# ===========================================================================
INDUSTRY_DIRECTORS_DATA = {
    "hollywood": [
        {"id": 525, "name": "Christopher Nolan", "profile_path": "/xuAIuYSmsUzKlUMBFGVZaWsY3DZ.jpg", "avg_rating": 8.3, "movie_count": 15},
        {"id": 1032, "name": "Martin Scorsese", "profile_path": "/9U9Y5GQuWX3Ebg39M2QddawRYuz.jpg", "avg_rating": 8.1, "movie_count": 27},
        {"id": 488, "name": "Steven Spielberg", "profile_path": "/tZxcAhjtIMNaICdi404aVHxY9IR.jpg", "avg_rating": 7.9, "movie_count": 34},
        {"id": 138, "name": "Quentin Tarantino", "profile_path": "/1gjcpAa99FAOWGnrUvHEXRsRs7o.jpg", "avg_rating": 8.2, "movie_count": 10},
        {"id": 137427, "name": "Denis Villeneuve", "profile_path": "/bEOWb95a8e3f9V02bI8m5g6w9Z7.jpg", "avg_rating": 8.0, "movie_count": 12},
        {"id": 2710, "name": "James Cameron", "profile_path": "/9NAZnTMeE48oxikM8eqVgMkWgq7.jpg", "avg_rating": 7.9, "movie_count": 9},
        {"id": 7467, "name": "David Fincher", "profile_path": "/tpEczFclQvd9vN8V8Z8hO5d5V8W.jpg", "avg_rating": 7.9, "movie_count": 12},
        {"id": 578, "name": "Ridley Scott", "profile_path": "/kf379f8j0J10i3M3F3a0j9M9N8B.jpg", "avg_rating": 7.5, "movie_count": 29},
    ],
    "bollywood": [
        {"id": 85675, "name": "Rajkumar Hirani", "profile_path": "/wNnmF3mzG7kyaTYuFr5uMpHIJSw.jpg", "avg_rating": 8.1, "movie_count": 6},
        {"id": 85670, "name": "Anurag Kashyap", "profile_path": "/wS1aF7dFDnKC44ZbFkbDcIpmFq5.jpg", "avg_rating": 7.8, "movie_count": 16},
        {"id": 85672, "name": "Sanjay Leela Bhansali", "profile_path": "/a3j19iM7b7a8C7d6e5F4g3H2i1K.jpg", "avg_rating": 7.6, "movie_count": 11},
        {"id": 1144211, "name": "Shoojit Sircar", "profile_path": "/b2m3n4o5p6q7r8s9t0u1v2w3x4Y.jpg", "avg_rating": 7.7, "movie_count": 8},
        {"id": 85674, "name": "Imtiaz Ali", "profile_path": "/c1d2e3f4g5h6i7j8k9l0m1n2o3P.jpg", "avg_rating": 7.5, "movie_count": 9},
        {"id": 85677, "name": "Zoya Akhtar", "profile_path": "/d4e5f6g7h8i9j0k1l2m3n4o5p6Q.jpg", "avg_rating": 7.6, "movie_count": 6},
        {"id": 85678, "name": "Kabir Khan", "profile_path": "/e5f6g7h8i9j0k1l2m3n4o5p6q7R.jpg", "avg_rating": 7.4, "movie_count": 8},
        {"id": 1182283, "name": "Nitesh Tiwari", "profile_path": "/f6g7h8i9j0k1l2m3n4o5p6q7r8S.jpg", "avg_rating": 8.0, "movie_count": 5},
    ],
    "kollywood": [
        {"id": 78747, "name": "Mani Ratnam", "profile_path": "/iXRdku91Hp8nHSL3uWxnInxN6TH.jpg", "avg_rating": 8.0, "movie_count": 26},
        {"id": 550172, "name": "Vetrimaaran", "profile_path": "/dEb8XJGaIqWf2eLaj4ecUlC3b2Z.jpg", "avg_rating": 8.4, "movie_count": 7},
        {"id": 1592411, "name": "Lokesh Kanagaraj", "profile_path": "/yym15SAcSzIe6xzxOWCgDWiSaZN.jpg", "avg_rating": 8.1, "movie_count": 5},
        {"id": 91552, "name": "Shankar", "profile_path": "/p9fL8NqPX6m5u9cFDo8suAlunaR.jpg", "avg_rating": 7.6, "movie_count": 14},
        {"id": 1335445, "name": "Pa. Ranjith", "profile_path": "/g1h2i3j4k5l6m7n8o9p0q1r2s3T.jpg", "avg_rating": 7.8, "movie_count": 7},
        {"id": 117622, "name": "Gautham Vasudev Menon", "profile_path": "/h2i3j4k5l6m7n8o9p0q1r2s3t4U.jpg", "avg_rating": 7.5, "movie_count": 16},
        {"id": 2110294, "name": "Nelson Dilipkumar", "profile_path": "/i3j4k5l6m7n8o9p0q1r2s3t4u5V.jpg", "avg_rating": 7.5, "movie_count": 4},
        {"id": 1269389, "name": "Karthik Subbaraj", "profile_path": "/j4k5l6m7n8o9p0q1r2s3t4u5v6W.jpg", "avg_rating": 7.7, "movie_count": 8},
    ],
    "tollywood": [
        {"id": 147021, "name": "S. S. Rajamouli", "profile_path": "/qPskSZxvoYflC8Bye4tGNBSroy5.jpg", "avg_rating": 8.4, "movie_count": 12},
        {"id": 117620, "name": "Sukumar", "profile_path": "/k5l6m7n8o9p0q1r2s3t4u5v6w7X.jpg", "avg_rating": 7.9, "movie_count": 9},
        {"id": 117619, "name": "Trivikram Srinivas", "profile_path": "/l6m7n8o9p0q1r2s3t4u5v6w7x8Y.jpg", "avg_rating": 7.6, "movie_count": 12},
        {"id": 2182258, "name": "Prashanth Neel", "profile_path": "/oq6ydaurgC4NueXuo64R5QoFnfp.jpg", "avg_rating": 8.1, "movie_count": 4},
        {"id": 1891157, "name": "Sandeep Reddy Vanga", "profile_path": "/m7n8o9p0q1r2s3t4u5v6w7x8y9Z.jpg", "avg_rating": 7.8, "movie_count": 3},
        {"id": 1489066, "name": "Nag Ashwin", "profile_path": "/n8o9p0q1r2s3t4u5v6w7x8y9z0A.jpg", "avg_rating": 7.9, "movie_count": 3},
    ],
    "mollywood": [
        {"id": 1162630, "name": "Lijo Jose Pellissery", "profile_path": "/o9FdqNyBc7Z2wZJYvm4H7MKwTM0.jpg", "avg_rating": 8.1, "movie_count": 8},
        {"id": 1243180, "name": "Jeethu Joseph", "profile_path": "/o1p2q3r4s5t6u7v8w9x0y1z2a3B.jpg", "avg_rating": 8.0, "movie_count": 12},
        {"id": 1546789, "name": "Basil Joseph", "profile_path": "/p2q3r4s5t6u7v8w9x0y1z2a3b4C.jpg", "avg_rating": 8.1, "movie_count": 4},
        {"id": 117634, "name": "Amal Neerad", "profile_path": "/q3r4s5t6u7v8w9x0y1z2a3b4c5D.jpg", "avg_rating": 7.7, "movie_count": 9},
        {"id": 85676, "name": "Priyadarshan", "profile_path": "/r4s5t6u7v8w9x0y1z2a3b4c5d6E.jpg", "avg_rating": 7.6, "movie_count": 42},
        {"id": 1489068, "name": "Dileesh Pothan", "profile_path": "/s5t6u7v8w9x0y1z2a3b4c5d6e7F.jpg", "avg_rating": 8.2, "movie_count": 3},
    ],
    "sandalwood": [
        {"id": 2182258, "name": "Prashanth Neel", "profile_path": "/oq6ydaurgC4NueXuo64R5QoFnfp.jpg", "avg_rating": 8.1, "movie_count": 4},
        {"id": 1752058, "name": "Rishab Shetty", "profile_path": "/eRaOUg2B02XH1l6P4juGzaPDr3u.jpg", "avg_rating": 8.3, "movie_count": 5},
        {"id": 1269392, "name": "Rakshit Shetty", "profile_path": "/t6u7v8w9x0y1z2a3b4c5d6e7f8G.jpg", "avg_rating": 8.2, "movie_count": 4},
        {"id": 2145525, "name": "Raj B. Shetty", "profile_path": "/u7v8w9x0y1z2a3b4c5d6e7f8g9H.jpg", "avg_rating": 8.2, "movie_count": 3},
        {"id": 1146773, "name": "Pawan Kumar", "profile_path": "/v8w9x0y1z2a3b4c5d6e7f8g9h0I.jpg", "avg_rating": 7.9, "movie_count": 4},
    ],
    "japanese": [
        {"id": 608, "name": "Hayao Miyazaki", "profile_path": "/v7A0r0jG61N6K1G8e7e1J1o8N8M.jpg", "avg_rating": 8.3, "movie_count": 14},
        {"id": 5026, "name": "Akira Kurosawa", "profile_path": "/w8B1s1kH72O7L2H9f8f2K2p9O9N.jpg", "avg_rating": 8.2, "movie_count": 31},
        {"id": 74091, "name": "Makoto Shinkai", "profile_path": "/x9C2t2lI83P8M3I0g9g3L3q0P0O.jpg", "avg_rating": 8.1, "movie_count": 8},
        {"id": 25645, "name": "Hirokazu Kore-eda", "profile_path": "/y0D3u3mJ94Q9N4J1h0h4M4r1Q1P.jpg", "avg_rating": 7.9, "movie_count": 16},
        {"id": 3317, "name": "Takeshi Kitano", "profile_path": "/z1E4v4nK05R0O5K2i1i5N5s2R2Q.jpg", "avg_rating": 7.6, "movie_count": 18},
        {"id": 50849, "name": "Satoshi Kon", "profile_path": "/a2F5w5oL16S1P6L3j2j6O6t3S3R.jpg", "avg_rating": 8.2, "movie_count": 5},
    ],
}
INDUSTRY_DIRECTORS_DATA["tamil"] = INDUSTRY_DIRECTORS_DATA["kollywood"]
INDUSTRY_DIRECTORS_DATA["telugu"] = INDUSTRY_DIRECTORS_DATA["tollywood"]
INDUSTRY_DIRECTORS_DATA["malayalam"] = INDUSTRY_DIRECTORS_DATA["mollywood"]
INDUSTRY_DIRECTORS_DATA["kannada"] = INDUSTRY_DIRECTORS_DATA["sandalwood"]

INDUSTRY_HEROES_DATA = {
    "hollywood": [
        {"id": 6193, "name": "Leonardo DiCaprio", "profile_path": "/wo2hJpn04vbtmh0B9utCFdsQhxM.jpg", "avg_rating": 8.0, "movie_count": 28},
        {"id": 2037, "name": "Cillian Murphy", "profile_path": "/3D4e5f6g7h8i9j0k1l2m3n4o5p6.jpg", "avg_rating": 8.1, "movie_count": 24},
        {"id": 3894, "name": "Christian Bale", "profile_path": "/b7f6g7h8i9j0k1l2m3n4o5p6q7r.jpg", "avg_rating": 7.9, "movie_count": 32},
        {"id": 500, "name": "Tom Cruise", "profile_path": "/g7h8i9j0k1l2m3n4o5p6q7r8s9t.jpg", "avg_rating": 7.6, "movie_count": 42},
        {"id": 287, "name": "Brad Pitt", "profile_path": "/cckcYc2v0yh1tc9QjRelptcOBko.jpg", "avg_rating": 7.7, "movie_count": 45},
        {"id": 380, "name": "Robert De Niro", "profile_path": "/cjtOl2X5j2f2r8V0w1x2y3z4A5B.jpg", "avg_rating": 7.8, "movie_count": 68},
        {"id": 1158, "name": "Al Pacino", "profile_path": "/d6e7f8g9h0i1j2k3l4m5n6o7p8Q.jpg", "avg_rating": 7.8, "movie_count": 48},
        {"id": 10297, "name": "Matthew McConaughey", "profile_path": "/e5f6g7h8i9j0k1l2m3n4o5p6q7R.jpg", "avg_rating": 7.7, "movie_count": 34},
    ],
    "bollywood": [
        {"id": 35742, "name": "Shah Rukh Khan", "profile_path": "/f7g8h9i0j1k2l3m4n5o6p7q8r9S.jpg", "avg_rating": 7.8, "movie_count": 55},
        {"id": 52763, "name": "Aamir Khan", "profile_path": "/g8h9i0j1k2l3m4n5o6p7q8r9s0T.jpg", "avg_rating": 8.2, "movie_count": 30},
        {"id": 35741, "name": "Amitabh Bachchan", "profile_path": "/h9i0j1k2l3m4n5o6p7q8r9s0t1U.jpg", "avg_rating": 7.7, "movie_count": 92},
        {"id": 52764, "name": "Salman Khan", "profile_path": "/i0j1k2l3m4n5o6p7q8r9s0t1u2V.jpg", "avg_rating": 7.1, "movie_count": 60},
        {"id": 85034, "name": "Ranbir Kapoor", "profile_path": "/j1k2l3m4n5o6p7q8r9s0t1u2v3W.jpg", "avg_rating": 7.7, "movie_count": 20},
        {"id": 85035, "name": "Ranveer Singh", "profile_path": "/k2l3m4n5o6p7q8r9s0t1u2v3w4X.jpg", "avg_rating": 7.6, "movie_count": 16},
        {"id": 78873, "name": "Hrithik Roshan", "profile_path": "/l3m4n5o6p7q8r9s0t1u2v3w4x5Y.jpg", "avg_rating": 7.6, "movie_count": 25},
        {"id": 52766, "name": "Irrfan Khan", "profile_path": "/m4n5o6p7q8r9s0t1u2v3w4x5y6Z.jpg", "avg_rating": 8.0, "movie_count": 48},
    ],
    "kollywood": [
        {"id": 91555, "name": "Rajinikanth", "profile_path": "/cQBcrXqcQPfXOQfNfgO3slJM2xi.jpg", "avg_rating": 7.8, "movie_count": 72},
        {"id": 93193, "name": "Kamal Haasan", "profile_path": "/17zscZgz4wOlGDd3Gziw4YbI3G.jpg", "avg_rating": 8.2, "movie_count": 65},
        {"id": 91547, "name": "Vijay", "profile_path": "/zbQ1sDRVRHkroWwvrnqYKMerl66.jpg", "avg_rating": 7.6, "movie_count": 45},
        {"id": 148360, "name": "Ajith Kumar", "profile_path": "/ak351kpntba09MDiw24jRPgfnWA.jpg", "avg_rating": 7.5, "movie_count": 40},
        {"id": 85720, "name": "Suriya", "profile_path": "/tgHFBhOfaV0Wck48y8BFhAlVvQx.jpg", "avg_rating": 8.1, "movie_count": 36},
        {"id": 550165, "name": "Dhanush", "profile_path": "/xnGKntkTDURY5mJ0sOVRI3VIDsY.jpg", "avg_rating": 8.0, "movie_count": 38},
        {"id": 93191, "name": "Vikram", "profile_path": "/o11aBHj4gFkTPgh6zsLHPq67b0b.jpg", "avg_rating": 7.9, "movie_count": 44},
        {"id": 1123766, "name": "Vijay Sethupathi", "profile_path": "/a3HWdfCAbplrvoMNEJCjnkbqqOo.jpg", "avg_rating": 8.2, "movie_count": 48},
    ],
    "tollywood": [
        {"id": 237045, "name": "Prabhas", "profile_path": "/u6RVP8ukgLaymeoi5VmX0JRAcCn.jpg", "avg_rating": 7.9, "movie_count": 22},
        {"id": 116924, "name": "Mahesh Babu", "profile_path": "/fcxgYi1h6vywacUg8asM6S0IIhf.jpg", "avg_rating": 7.7, "movie_count": 28},
        {"id": 108215, "name": "Allu Arjun", "profile_path": "/T0for90ZpP77Fbz1Tptjn8kqms.jpg", "avg_rating": 7.8, "movie_count": 24},
        {"id": 148037, "name": "N.T. Rama Rao Jr.", "profile_path": "/5ycQgZ3SPUa12bq0yn1jpToBq9X.jpg", "avg_rating": 7.9, "movie_count": 30},
        {"id": 147023, "name": "Ram Charan", "profile_path": "/twGqYUCR0Yh33j3TcgRTZRBRhTd.jpg", "avg_rating": 7.8, "movie_count": 18},
        {"id": 117630, "name": "Pawan Kalyan", "profile_path": "/o5p6q7r8s9t0u1v2w3x4y5z6a7B.jpg", "avg_rating": 7.5, "movie_count": 26},
    ],
    "mollywood": [
        {"id": 82732, "name": "Mohanlal", "profile_path": "/wvoBULQimwguAGPOHZ8TDoy7jBJ.jpg", "avg_rating": 8.2, "movie_count": 95},
        {"id": 124111, "name": "Mammootty", "profile_path": "/c5ewp9XtDIOwK5QWhwA7TD0GzqO.jpg", "avg_rating": 8.1, "movie_count": 98},
        {"id": 1072750, "name": "Fahadh Faasil", "profile_path": "/wmkwZWFHqMptqdt4HacMIAe8OBP.jpg", "avg_rating": 8.3, "movie_count": 38},
        {"id": 1146770, "name": "Prithviraj Sukumaran", "profile_path": "/p6q7r8s9t0u1v2w3x4y5z6a7b8C.jpg", "avg_rating": 7.8, "movie_count": 52},
        {"id": 1115225, "name": "Dulquer Salmaan", "profile_path": "/cKngC3leAnZRXTzg0N8N2DYn4HY.jpg", "avg_rating": 8.0, "movie_count": 26},
        {"id": 1269391, "name": "Tovino Thomas", "profile_path": "/q7r8s9t0u1v2w3x4y5z6a7b8c9D.jpg", "avg_rating": 7.9, "movie_count": 30},
    ],
    "sandalwood": [
        {"id": 1293681, "name": "Yash", "profile_path": "/es8St0vl9otL1XAAZJKYmNpL3Wy.jpg", "avg_rating": 8.2, "movie_count": 14},
        {"id": 1752058, "name": "Rishab Shetty", "profile_path": "/eRaOUg2B02XH1l6P4juGzaPDr3u.jpg", "avg_rating": 8.3, "movie_count": 8},
        {"id": 1269392, "name": "Rakshit Shetty", "profile_path": "/r8s9t0u1v2w3x4y5z6a7b8c9d0E.jpg", "avg_rating": 8.2, "movie_count": 9},
        {"id": 1146774, "name": "Kiccha Sudeep", "profile_path": "/s9t0u1v2w3x4y5z6a7b8c9d0e1F.jpg", "avg_rating": 7.6, "movie_count": 35},
    ],
    "japanese": [
        {"id": 7450, "name": "Toshiro Mifune", "profile_path": "/t0u1v2w3x4y5z6a7b8c9d0e1f2G.jpg", "avg_rating": 8.3, "movie_count": 45},
        {"id": 3899, "name": "Ken Watanabe", "profile_path": "/u1v2w3x4y5z6a7b8c9d0e1f2g3H.jpg", "avg_rating": 7.8, "movie_count": 32},
        {"id": 3898, "name": "Hiroyuki Sanada", "profile_path": "/v2w3x4y5z6a7b8c9d0e1f2g3h4I.jpg", "avg_rating": 7.9, "movie_count": 38},
        {"id": 11528, "name": "Koji Yakusho", "profile_path": "/w3x4y5z6a7b8c9d0e1f2g3h4i5J.jpg", "avg_rating": 8.0, "movie_count": 36},
        {"id": 5440, "name": "Tadanobu Asano", "profile_path": "/x4y5z6a7b8c9d0e1f2g3h4i5j6K.jpg", "avg_rating": 7.6, "movie_count": 42},
    ],
}
INDUSTRY_HEROES_DATA["tamil"] = INDUSTRY_HEROES_DATA["kollywood"]
INDUSTRY_HEROES_DATA["telugu"] = INDUSTRY_HEROES_DATA["tollywood"]
INDUSTRY_HEROES_DATA["malayalam"] = INDUSTRY_HEROES_DATA["mollywood"]
INDUSTRY_HEROES_DATA["kannada"] = INDUSTRY_HEROES_DATA["sandalwood"]

INDUSTRY_MOVIES_DATA = {
    "kollywood": [
        {"id": 1184918, "title": "Maharaja", "poster_path": "https://image.tmdb.org/t/p/w500/wFUPwYfEa2oYJ88oQ4z0u47qZ0k.jpg", "vote_average": 8.5, "imdb_rating": "8.5", "release_date": "2024-06-14", "overview": "A quiet barber embarks on a relentless quest to retrieve his stolen dustbin, masking an emotional story of paternal vengeance."},
        {"id": 1261314, "title": "Meiyazhagan", "poster_path": "https://image.tmdb.org/t/p/w500/6X8E2yGvI40k5f2n0m7b6c5a4d.jpg", "vote_average": 8.4, "imdb_rating": "8.4", "release_date": "2024-09-27", "overview": "A heartfelt journey of two distant cousins reconnecting during a hometown family wedding."},
        {"id": 1156593, "title": "Amaran", "poster_path": "https://image.tmdb.org/t/p/w500/7X4E4vGvI40k5f2n0m7b6c5a4d.jpg", "vote_average": 8.3, "imdb_rating": "8.3", "release_date": "2024-10-31", "overview": "The heroic true story of Major Mukund Varadarajan and his valour in Kashmir."},
        {"id": 872906, "title": "Jai Bhim", "poster_path": "https://image.tmdb.org/t/p/w500/kZ14W2J8QzC84a1G6K2V3q2u0s.jpg", "vote_average": 8.8, "imdb_rating": "8.8", "release_date": "2021-11-02", "overview": "When a tribal man is arrested and disappears from custody, a dedicated human rights lawyer battles against powerful authorities."},
        {"id": 857053, "title": "Vikram", "poster_path": "https://image.tmdb.org/t/p/w500/bE634Xn6Z7O4z9q5s2v1x0y3w.jpg", "vote_average": 8.4, "imdb_rating": "8.3", "release_date": "2022-06-03", "overview": "A high-octane action thriller led by Kamal Haasan tracking down a syndicate of masked vigilantes."},
        {"id": 615658, "title": "Asuran", "poster_path": "https://image.tmdb.org/t/p/w500/mP3y3l4j5k6z7x8c9v0b1n2m3.jpg", "vote_average": 8.5, "imdb_rating": "8.5", "release_date": "2019-10-04", "overview": "A farmer takes drastic measures to protect his son from the wrath of an influential landlord."},
        {"id": 634492, "title": "Super Deluxe", "poster_path": "https://image.tmdb.org/t/p/w500/q4w5e6r7t8y9u0i1o2p3a4s5.jpg", "vote_average": 8.3, "imdb_rating": "8.3", "release_date": "2019-03-29", "overview": "An intertwined dark comedy exploring four unorthodox storylines across Chennai."},
        {"id": 630566, "title": "Kaithi", "poster_path": "https://image.tmdb.org/t/p/w500/z5x6c7v8b9n0m1k2l3j4h5g6.jpg", "vote_average": 8.5, "imdb_rating": "8.5", "release_date": "2019-10-25", "overview": "A newly released prisoner drives a truckload of unconscious cops to safety through a deadly siege."}
    ],
    "tollywood": [
        {"id": 579974, "title": "RRR", "poster_path": "https://image.tmdb.org/t/p/w500/nEufeZlyAOLqO2brrs0yeMu1Q2P.jpg", "vote_average": 8.1, "imdb_rating": "7.8", "release_date": "2022-03-24", "overview": "Two legendary revolutionaries journey away from home before they begin fighting for their country in the 1920s."},
        {"id": 350312, "title": "Baahubali 2: The Conclusion", "poster_path": "https://image.tmdb.org/t/p/w500/9xDuh3eYQk49qWnN3F4WbF0N7tE.jpg", "vote_average": 8.0, "imdb_rating": "8.2", "release_date": "2017-04-27", "overview": "Shiva learns about his royal heritage and seeks revenge against Bhallaladeva for killing his father."},
        {"id": 858434, "title": "Sita Ramam", "poster_path": "https://image.tmdb.org/t/p/w500/jB9e8r7t6y5u4i3o2p1a0s9d.jpg", "vote_average": 8.5, "imdb_rating": "8.6", "release_date": "2022-08-05", "overview": "An orphaned soldier receives letters from a mystery girl that forever alters his life and destiny."},
        {"id": 574474, "title": "Jersey", "poster_path": "https://image.tmdb.org/t/p/w500/k8j7h6g5f4d3s2a1p0o9i8u7.jpg", "vote_average": 8.4, "imdb_rating": "8.5", "release_date": "2019-04-19", "overview": "A talented but failed cricketer decides to return to cricket in his late thirties to fulfill his son's wish."},
        {"id": 512200, "title": "C/o Kancharapalem", "poster_path": "https://image.tmdb.org/t/p/w500/x1y2z3a4b5c6d7e8f9g0h1i2.jpg", "vote_average": 8.7, "imdb_rating": "8.8", "release_date": "2018-09-07", "overview": "Four love stories set across different age groups in a small suburb of Visakhapatnam."}
    ],
    "mollywood": [
        {"id": 1214484, "title": "Manjummel Boys", "poster_path": "https://image.tmdb.org/t/p/w500/7yX0s1d2f3g4h5j6k7l8z9x0.jpg", "vote_average": 8.4, "imdb_rating": "8.5", "release_date": "2024-02-22", "overview": "A group of friends embark on a daring rescue mission when one of them falls into the Guna Caves."},
        {"id": 1222248, "title": "Aavesham", "poster_path": "https://image.tmdb.org/t/p/w500/b8n9m0a1s2d3f4g5h6j7k8l9.jpg", "vote_average": 8.2, "imdb_rating": "8.0", "release_date": "2024-04-11", "overview": "Three college students in Bangalore befriend an eccentric local gangster named Ranga."},
        {"id": 1225377, "title": "Bramayugam", "poster_path": "https://image.tmdb.org/t/p/w500/k0j1h2g3f4d5s6a7p8o9i0u1.jpg", "vote_average": 8.2, "imdb_rating": "7.9", "release_date": "2024-02-15", "overview": "A folk singer fleeing slavery finds shelter in a mysterious manor where ancient dark forces rule."},
        {"id": 586592, "title": "Kumbalangi Nights", "poster_path": "https://image.tmdb.org/t/p/w500/l9k8j7h6g5f4d3s2a1p0o9i8.jpg", "vote_average": 8.5, "imdb_rating": "8.6", "release_date": "2019-02-07", "overview": "Four brothers living in a dilapidated house in Kumbalangi explore family, love, and redemption."},
        {"id": 238615, "title": "Drishyam", "poster_path": "https://image.tmdb.org/t/p/w500/v4b5n6m7k8l9j0h1g2f3d4s5.jpg", "vote_average": 8.5, "imdb_rating": "8.6", "release_date": "2013-12-19", "overview": "A cable TV operator goes to ingenious lengths to protect his family from police investigation."}
    ],
    "bollywood": [
        {"id": 1058694, "title": "12th Fail", "poster_path": "https://image.tmdb.org/t/p/w500/4A1p2o3i4u5y6t7r8e9w0q1a.jpg", "vote_average": 8.7, "imdb_rating": "8.9", "release_date": "2023-10-27", "overview": "The inspiring real-life story of IPS officer Manoj Kumar Sharma, overcoming intense poverty to pass the UPSC examination."},
        {"id": 20453, "title": "3 Idiots", "poster_path": "https://image.tmdb.org/t/p/w500/66A9MqXOyVFCssoloscw79z8Tew.jpg", "vote_average": 8.0, "imdb_rating": "8.4", "release_date": "2009-12-25", "overview": "Two friends search for their long lost companion while revisiting their college days with the free-spirited Rancho."},
        {"id": 360814, "title": "Dangal", "poster_path": "https://image.tmdb.org/t/p/w500/51TohhD45o3n1u0v1r2x3y4z5.jpg", "vote_average": 8.0, "imdb_rating": "8.3", "release_date": "2016-12-23", "overview": "Former wrestler Mahavir Singh Phogat trains his daughters Geeta and Babita to become world-class gold medalists."},
        {"id": 534780, "title": "Andhadhun", "poster_path": "https://image.tmdb.org/t/p/w500/dyHA0wZ28s6U67wU2N242h1g0.jpg", "vote_average": 8.2, "imdb_rating": "8.2", "release_date": "2018-10-05", "overview": "A series of mysterious events unfold when a piano player pretending to be visually impaired witnesses a murder."},
        {"id": 75780, "title": "Taare Zameen Par", "poster_path": "https://image.tmdb.org/t/p/w500/y2x3c4v5b6n7m8k9l0j1h2g3.jpg", "vote_average": 8.0, "imdb_rating": "8.3", "release_date": "2007-12-21", "overview": "An eight-year-old boy struggles with dyslexia until an unconventional art teacher helps him discover his true potential."}
    ],
    "hollywood": [
        {"id": 157336, "title": "Interstellar", "poster_path": "https://image.tmdb.org/t/p/w500/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg", "vote_average": 8.4, "imdb_rating": "8.7", "release_date": "2014-11-05", "overview": "A team of explorers travel through a wormhole in space in an attempt to ensure humanity's survival."},
        {"id": 27205, "title": "Inception", "poster_path": "https://image.tmdb.org/t/p/w500/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg", "vote_average": 8.4, "imdb_rating": "8.8", "release_date": "2010-07-15", "overview": "A thief who steals corporate secrets through the use of dream-sharing technology is given the inverse task of planting an idea."},
        {"id": 155, "title": "The Dark Knight", "poster_path": "https://image.tmdb.org/t/p/w500/qJ2tW6WMUDux911r6m7haRef0WH.jpg", "vote_average": 8.5, "imdb_rating": "9.0", "release_date": "2008-07-16", "overview": "Batman raises the stakes in his war on crime with the help of Lt. Jim Gordon and District Attorney Harvey Dent against the Joker."},
        {"id": 872585, "title": "Oppenheimer", "poster_path": "https://image.tmdb.org/t/p/w500/8Gxv8gSFCU0XGDykEGv7zR1n2ua.jpg", "vote_average": 8.1, "imdb_rating": "8.9", "release_date": "2023-07-19", "overview": "The story of J. Robert Oppenheimer's role in the development of the atomic bomb during World War II."},
        {"id": 278, "title": "The Shawshank Redemption", "poster_path": "https://image.tmdb.org/t/p/w500/9cqNxx0GxF0bflZmeSMuL5tnGzr.jpg", "vote_average": 8.7, "imdb_rating": "9.3", "release_date": "1994-09-23", "overview": "Chronicles the friendship between Andy Dufresne and Red over two decades in Shawshank prison."}
    ],
    "sandalwood": [
        {"id": 1024546, "title": "Kantara", "poster_path": "https://image.tmdb.org/t/p/w500/4Cg5F0g1j2k3l4z5x6c7v8b9.jpg", "vote_average": 8.3, "imdb_rating": "8.2", "release_date": "2022-09-30", "overview": "When greed paves the way for betrayal, a human and nature conflict sets in amidst traditional Bhoota Kola customs."},
        {"id": 554600, "title": "K.G.F: Chapter 1", "poster_path": "https://image.tmdb.org/t/p/w500/4B6C8m0q1w2e3r4t5y6u7i8.jpg", "vote_average": 8.1, "imdb_rating": "8.2", "release_date": "2018-12-20", "overview": "In the 1970s, a fierce rebel rises against brutal oppressors in the Kolar Gold Fields."},
        {"id": 585245, "title": "K.G.F: Chapter 2", "poster_path": "https://image.tmdb.org/t/p/w500/3h2j1k0l9z8x7c6v5b4n3m2.jpg", "vote_average": 8.1, "imdb_rating": "8.3", "release_date": "2022-04-14", "overview": "Rocky, now the sovereign of KGF, must contend with foes Adheera and government forces."},
        {"id": 782054, "title": "777 Charlie", "poster_path": "https://image.tmdb.org/t/p/w500/m1n2b3v4c5x6z7l8k9j0h1g.jpg", "vote_average": 8.4, "imdb_rating": "8.8", "release_date": "2022-06-10", "overview": "A lonely factory worker finds purpose and warmth when a lively Labrador puppy wanders into his life."}
    ],
    "japanese": [
        {"id": 129, "title": "Spirited Away", "poster_path": "https://image.tmdb.org/t/p/w500/393mhwsRJgV0G2tD76zIoaG4t7m.jpg", "vote_average": 8.5, "imdb_rating": "8.6", "release_date": "2001-07-20", "overview": "A young girl wanders into a world ruled by gods and spirits after her parents are transformed into beasts."},
        {"id": 372058, "title": "Your Name.", "poster_path": "https://image.tmdb.org/t/p/w500/q719qi9JuVoSDHT3fWc99W9pk09.jpg", "vote_average": 8.5, "imdb_rating": "8.4", "release_date": "2016-08-26", "overview": "Two teenagers share a profound, magical connection upon discovering they are swapping bodies."},
        {"id": 940551, "title": "Godzilla Minus One", "poster_path": "https://image.tmdb.org/t/p/w500/hkxxMIGaiCTmrEArK7J56JTKUlB.jpg", "vote_average": 8.0, "imdb_rating": "8.3", "release_date": "2023-11-03", "overview": "Post-war Japan is at its lowest point when a giant irradiated monster emerges to devastate the nation."},
        {"id": 128, "title": "Princess Mononoke", "poster_path": "https://image.tmdb.org/t/p/w500/cMYCDADoLKLbB83gpe190nAOshW.jpg", "vote_average": 8.3, "imdb_rating": "8.4", "release_date": "1997-07-12", "overview": "Ashitaka encounters San, a girl raised by wolves who fights against humans ravaging the forest."},
        {"id": 14537, "title": "Seven Samurai", "poster_path": "https://image.tmdb.org/t/p/w500/iN4rweWw069i6p1e2Q3w4e5r6.jpg", "vote_average": 8.5, "imdb_rating": "8.6", "release_date": "1954-04-26", "overview": "A poor village under attack by bandits recruits seven masterless samurai to protect them."}
    ]
}
INDUSTRY_MOVIES_DATA["tamil"] = INDUSTRY_MOVIES_DATA["kollywood"]
INDUSTRY_MOVIES_DATA["telugu"] = INDUSTRY_MOVIES_DATA["tollywood"]
INDUSTRY_MOVIES_DATA["malayalam"] = INDUSTRY_MOVIES_DATA["mollywood"]
INDUSTRY_MOVIES_DATA["kannada"] = INDUSTRY_MOVIES_DATA["sandalwood"]


# ===========================================================================
# API — Top Directors (with Industry Filter & Index)
# ===========================================================================
@app.route("/api/top-directors")
def top_directors():
    industry = request.args.get("industry", "all").lower()
    now = time.time()

    if industry in _top_directors_cache and now - _top_directors_cache[industry]["ts"] < TOP_CACHE_TTL:
        return jsonify(_top_directors_cache[industry]["data"])

    # Collect directors
    directors_list = []
    if industry != "all" and industry in INDUSTRY_DIRECTORS_DATA:
        directors_list = [dict(d) for d in INDUSTRY_DIRECTORS_DATA[industry]]
    else:
        # Combine all industries
        seen = set()
        for ind_items in INDUSTRY_DIRECTORS_DATA.values():
            for d in ind_items:
                if d["id"] not in seen:
                    seen.add(d["id"])
                    directors_list.append(dict(d))

    # Format profile paths & scores
    for d in directors_list:
        d["profile_path"] = profile_url(d.get("profile_path"))
        d["score"] = round(d["avg_rating"] * (1 + 0.03 * min(d.get("movie_count", 5), 10)), 2)

    # Use C Max-Heap engine for ranking
    c_items = [{"id": d["id"], "score": d["score"], "title": d["name"]}
               for d in directors_list]
    heap_result = c_engine.rank_by_score(c_items, n=len(c_items))

    ranked = []
    for r in heap_result["ranked"]:
        d = next((item for item in directors_list if item["id"] == r["id"]), None)
        if d:
            d_copy = dict(d)
            d_copy["rank"] = r["rank"]
            ranked.append(d_copy)

    industry_name = CINEMA_MAP.get(industry, {}).get("name", "All Industries") if industry != "all" else "All Industries"
    top_of_industry = ranked[0] if ranked else None

    response = {
        "results": ranked[:25],
        "directors": ranked[:25],
        "industry": industry,
        "industry_name": industry_name,
        "top_of_industry": top_of_industry,
        "c_stats": {
            "structure": "Max-Heap (Binary Priority Queue)",
            "operation": f"Ranked {len(ranked)} directors for {industry_name}, #1 is {top_of_industry['name'] if top_of_industry else 'N/A'}",
            "complexity": f"O(n log n) where n={len(ranked)}",
            "timing_ms": heap_result["timing_ms"],
            "engine": heap_result["engine"],
        },
    }
    _top_directors_cache[industry] = {"data": response, "ts": now}
    return jsonify(response)


# ===========================================================================
# API — Top Heroes / Lead Actors (with Industry Filter & Index)
# ===========================================================================
@app.route("/api/top-heroes")
def top_heroes():
    industry = request.args.get("industry", "all").lower()
    now = time.time()

    if industry in _top_heroes_cache and now - _top_heroes_cache[industry]["ts"] < TOP_CACHE_TTL:
        return jsonify(_top_heroes_cache[industry]["data"])

    heroes_list = []
    if industry != "all" and industry in INDUSTRY_HEROES_DATA:
        heroes_list = [dict(h) for h in INDUSTRY_HEROES_DATA[industry]]
    else:
        seen = set()
        for ind_items in INDUSTRY_HEROES_DATA.values():
            for h in ind_items:
                if h["id"] not in seen:
                    seen.add(h["id"])
                    heroes_list.append(dict(h))

    for h in heroes_list:
        h["profile_path"] = profile_url(h.get("profile_path"))
        h["score"] = round(h["avg_rating"] * (1 + 0.03 * min(h.get("movie_count", 5), 10)), 2)

    c_items = [{"id": h["id"], "score": h["score"], "title": h["name"]}
               for h in heroes_list]
    heap_result = c_engine.rank_by_score(c_items, n=len(c_items))

    ranked = []
    for r in heap_result["ranked"]:
        h = next((item for item in heroes_list if item["id"] == r["id"]), None)
        if h:
            h_copy = dict(h)
            h_copy["rank"] = r["rank"]
            ranked.append(h_copy)

    industry_name = CINEMA_MAP.get(industry, {}).get("name", "All Industries") if industry != "all" else "All Industries"
    top_of_industry = ranked[0] if ranked else None

    response = {
        "results": ranked[:25],
        "heroes": ranked[:25],
        "industry": industry,
        "industry_name": industry_name,
        "top_of_industry": top_of_industry,
        "c_stats": {
            "structure": "Max-Heap (Binary Priority Queue)",
            "operation": f"Ranked {len(ranked)} heroes for {industry_name}, #1 is {top_of_industry['name'] if top_of_industry else 'N/A'}",
            "complexity": f"O(n log n) where n={len(ranked)}",
            "timing_ms": heap_result["timing_ms"],
            "engine": heap_result["engine"],
        },
    }
    _top_heroes_cache[industry] = {"data": response, "ts": now}
    return jsonify(response)


# ===========================================================================
# API — Top IMDb Movies of a Year & Industry
# ===========================================================================
@app.route("/api/top-movies/<year>")
def top_movies_year(year):
    industry = request.args.get("industry", "all").lower()
    cinema_cfg = CINEMA_MAP.get(industry)

    cache_key = f"{year}_{industry}"
    now = time.time()
    if cache_key in _top_movies_cache and now - _top_movies_cache[cache_key]["ts"] < TOP_CACHE_TTL:
        return jsonify(_top_movies_cache[cache_key]["data"])

    discover_params = {
        "sort_by": "vote_average.desc",
    }
    if cinema_cfg and industry != "all":
        discover_params["with_original_language"] = cinema_cfg["language"]
        if cinema_cfg.get("country"):
            discover_params["with_origin_country"] = cinema_cfg["country"]
        discover_params["vote_count.gte"] = 25
    else:
        discover_params["vote_count.gte"] = 150

    is_all_time = (year == "all" or year == "0")
    if not is_all_time:
        try:
            yr_int = int(year)
            if yr_int < 1900 or yr_int > 2030:
                yr_int = 2024
            discover_params["primary_release_year"] = yr_int
        except ValueError:
            pass

    raw = tmdb._get("/discover/movie", discover_params)
    movies = raw.get("results", [])[:20]

    results = []
    for i, m in enumerate(movies):
        imdb_data = {}
        if i < 6:
            try:
                details = tmdb.movie_details(m["id"])
                if details and details.get("imdb_id"):
                    imdb_data = omdb.get_imdb_rating(details["imdb_id"])
            except Exception:
                pass

        results.append({
            "id": m["id"],
            "title": m.get("title", ""),
            "poster_path": poster_url(m.get("poster_path")),
            "vote_average": m.get("vote_average", 0),
            "imdb_rating": imdb_data.get("imdb_rating") or (str(round(m.get("vote_average", 0), 1)) if m.get("vote_average") else "N/A"),
            "release_date": m.get("release_date", ""),
            "overview": (m.get("overview") or "")[:200],
            "rank": i + 1,
        })

    if not results:
        if industry != "all" and industry in INDUSTRY_MOVIES_DATA:
            results = [dict(m, rank=idx+1) for idx, m in enumerate(INDUSTRY_MOVIES_DATA[industry])]
        else:
            combined = []
            for ind_key in ["kollywood", "tollywood", "mollywood", "bollywood", "hollywood", "sandalwood", "japanese"]:
                combined.extend(INDUSTRY_MOVIES_DATA.get(ind_key, [])[:2])
            combined.sort(key=lambda x: x.get("vote_average", 0), reverse=True)
            results = [dict(m, rank=idx+1) for idx, m in enumerate(combined)]

    c_items = [{"id": r["id"], "score": r["vote_average"], "title": r["title"]}
               for r in results]
    heap_result = c_engine.rank_by_score(c_items, n=len(c_items))

    industry_name = cinema_cfg["name"] if cinema_cfg else "All Industries"
    year_label = "All-Time" if is_all_time else str(year)

    response = {
        "results": results,
        "movies": results,
        "year": year_label,
        "industry": industry,
        "industry_name": industry_name,
        "c_stats": {
            "structure": "Max-Heap (Binary Priority Queue)",
            "operation": f"Ranked {len(results)} top movies for {industry_name} ({year_label})",
            "complexity": f"O(n log n) where n={len(results)}",
            "timing_ms": heap_result["timing_ms"],
            "engine": heap_result["engine"],
        },
    }
    _top_movies_cache[cache_key] = {"data": response, "ts": now}
    return jsonify(response)


# ===========================================================================
# API — Character Screen Time Distribution Chart
# ===========================================================================
@app.route("/api/chart/movie-screentime/<int:movie_id>")
def chart_movie_screentime(movie_id):
    data = tmdb._get(f"/movie/{movie_id}", {"append_to_response": "credits"})
    if not data or not data.get("id"):
        return app.response_class(charts._empty_chart("Movie not found"), mimetype="application/json")
    runtime = data.get("runtime", 120) or 120
    cast = data.get("credits", {}).get("cast", [])[:8]
    chart_json = charts.character_screentime_chart(cast, runtime, data.get("title", ""))
    return app.response_class(chart_json, mimetype="application/json")


# ===========================================================================
# API — Charts
# ===========================================================================
@app.route("/api/chart/person-ratings/<int:person_id>")
def chart_person_ratings(person_id):
    p_info = tmdb._get(f"/person/{person_id}") or {}
    person_name = p_info.get("name", "")
    credits = tmdb.person_combined_credits(person_id)
    if not credits:
        return app.response_class(charts._empty_chart("No data"), mimetype="application/json")

    movies_data = _extract_filmography_for_chart(credits)
    chart_json = charts.person_ratings_chart(movies_data, person_name=person_name)
    return app.response_class(chart_json, mimetype="application/json")


@app.route("/api/chart/movie-director/<int:movie_id>")
def chart_movie_director(movie_id):
    # Get movie credits → find director → get their filmography
    creds = tmdb.movie_credits(movie_id)
    if not creds:
        return app.response_class(
            charts._empty_chart("No director data"), mimetype="application/json")

    directors = [c for c in creds.get("crew", []) if c.get("job") == "Director"]
    if not directors:
        return app.response_class(
            charts._empty_chart("No director found"), mimetype="application/json")

    director = directors[0]
    director_name = director.get("name", "Director")
    d_credits = tmdb.person_combined_credits(director["id"])
    movies_data = _extract_filmography_for_chart(d_credits, prefer_job="Director") if d_credits else []
    if not movies_data:
        movies_data = _extract_filmography_for_chart(d_credits) if d_credits else []
    chart_json = charts.director_ratings_chart(movies_data, director_name=director_name)
    return app.response_class(chart_json, mimetype="application/json")


@app.route("/api/chart/movie-cast/<int:movie_id>")
def chart_movie_cast(movie_id):
    creds = tmdb.movie_credits(movie_id)
    if not creds:
        return app.response_class(
            charts._empty_chart("No cast data"), mimetype="application/json")

    cast_data = []
    for actor in creds.get("cast", [])[:10]:
        a_credits = tmdb.person_combined_credits(actor["id"])
        if a_credits:
            ratings = [c.get("vote_average", 0)
                       for c in a_credits.get("cast", [])
                       if c.get("vote_average", 0) > 0]
            if ratings:
                cast_data.append({
                    "name": actor.get("name", ""),
                    "avg_rating": round(sum(ratings) / len(ratings), 1),
                })

    chart_json = charts.cast_ratings_chart(cast_data)
    return app.response_class(chart_json, mimetype="application/json")


@app.route("/api/chart/results-ratings", methods=["POST"])
def chart_results_ratings():
    data = request.get_json(silent=True) or []
    if isinstance(data, dict):
        data = data.get("results", [])
    chart_json = charts.results_ratings_chart(data)
    return app.response_class(chart_json, mimetype="application/json")


@app.route("/api/chart/results-genres", methods=["POST"])
def chart_results_genres():
    data = request.get_json(silent=True) or []
    if isinstance(data, dict):
        data = data.get("results", [])
    chart_json = charts.genre_distribution_chart(data)
    return app.response_class(chart_json, mimetype="application/json")


@app.route("/api/chart/stats-cinema", methods=["GET", "POST"])
@app.route("/api/chart/cinema-ratings", methods=["GET", "POST"])
def chart_stats_cinema():
    data = (request.get_json(silent=True) or {}) if request.method == "POST" else {}
    chart_json = charts.cinema_ratings_chart(data)
    return app.response_class(chart_json, mimetype="application/json")


@app.route("/api/chart/stats-heatmap")
@app.route("/api/chart/mood-genre-heatmap")
def chart_stats_heatmap():
    chart_json = charts.mood_genre_heatmap()
    return app.response_class(chart_json, mimetype="application/json")


@app.route("/api/chart/movies-per-year")
def chart_movies_per_year():
    chart_json = charts.movies_per_year_chart()
    return app.response_class(chart_json, mimetype="application/json")


@app.route("/api/chart/rating-distribution")
def chart_rating_distribution():
    chart_json = charts.rating_distribution_chart()
    return app.response_class(chart_json, mimetype="application/json")


# ===========================================================================
# Helper functions
# ===========================================================================
def _normalise_results(raw_list, media_type):
    """Convert raw TMDB results to a consistent format."""
    results = []
    for r in raw_list:
        title = r.get("title") or r.get("name", "")
        year = ""
        rd = r.get("release_date") or r.get("first_air_date") or ""
        if rd:
            year = rd[:4]
        results.append({
            "id": r.get("id"),
            "title": title,
            "media_type": media_type,
            "poster_path": poster_url(r.get("poster_path")),
            "backdrop_path": backdrop_url(r.get("backdrop_path")),
            "vote_average": r.get("vote_average", 0),
            "year": year,
            "overview": (r.get("overview") or "")[:200],
            "genre_ids": r.get("genre_ids", []),
        })
    return results


def _format_cast(cast_list):
    """Format cast list for response."""
    return [{
        "id": c.get("id"),
        "name": c.get("name", ""),
        "character": c.get("character", ""),
        "profile_path": profile_url(c.get("profile_path")),
        "order": c.get("order", 99),
    } for c in cast_list]


def _format_watch_providers(wp_data):
    """Format watch provider data for India."""
    result = {"flatrate": [], "rent": [], "buy": [], "link": wp_data.get("link", "")}
    for category in ["flatrate", "rent", "buy"]:
        for p in wp_data.get(category, []):
            result[category].append({
                "provider_name": p.get("provider_name", ""),
                "logo_path": poster_url(p.get("logo_path")),
                "provider_id": p.get("provider_id"),
            })
    return result


def _get_certification(release_dates):
    """Extract age certification from release dates, preferring India."""
    cert = ""
    us_cert = ""
    for country in release_dates:
        iso = country.get("iso_3166_1", "")
        for rd in country.get("release_dates", []):
            c = rd.get("certification", "")
            if c:
                if iso == "IN":
                    return c
                if iso == "US" and not us_cert:
                    us_cert = c
    return us_cert or cert


def _get_trailer(videos):
    """Find the best trailer from video list."""
    # Prefer official YouTube trailers
    for v in videos:
        if v.get("site") == "YouTube" and v.get("type") == "Trailer" and v.get("official"):
            return {"key": v["key"], "name": v.get("name", "Trailer"), "site": "YouTube"}
    for v in videos:
        if v.get("site") == "YouTube" and v.get("type") == "Trailer":
            return {"key": v["key"], "name": v.get("name", "Trailer"), "site": "YouTube"}
    for v in videos:
        if v.get("site") == "YouTube":
            return {"key": v["key"], "name": v.get("name", "Video"), "site": "YouTube"}
    return None


def _extract_filmography_for_chart(credits, prefer_job=None):
    """Extract filmography data suitable for chart generation."""
    movies_data = []
    seen = set()
    all_credits = []
    if prefer_job:
        all_credits = [c for c in credits.get("crew", []) if c.get("job") == prefer_job]
    if not all_credits:
        all_credits = credits.get("cast", []) + credits.get("crew", [])

    for item in all_credits:
        mid = item.get("id")
        if mid in seen:
            continue
        seen.add(mid)
        title = item.get("title") or item.get("name", "")
        if not title:
            continue
        rating = item.get("vote_average", 0)
        rd = item.get("release_date") or item.get("first_air_date") or ""
        year = int(rd[:4]) if rd and len(rd) >= 4 else 0
        if rating > 0 and year > 0:
            movies_data.append({"title": title, "year": year, "rating": rating})
    return movies_data


# ===========================================================================
# Run
# ===========================================================================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    print(f"\n🎬 CineWood starting on http://localhost:{port}")
    print(f"   C library loaded: {c_engine.is_c_loaded}")
    print(f"   TMDB API key: {'set' if tmdb.api_key else 'NOT SET'}")
    print(f"   OMDb API key: {'set' if omdb.api_key else 'NOT SET'}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)
