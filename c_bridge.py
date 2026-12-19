"""
c_bridge.py — Python ctypes wrapper for the CineMood C shared library

Provides a high-level CinemoodEngine class that wraps the C trie,
hash table, heap, and graph data structures. Falls back to pure-Python
implementations if the shared library cannot be loaded.
"""

import ctypes
import ctypes.util
import logging
import os
import platform
import time

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants matching common.h
# ---------------------------------------------------------------------------
MAX_TITLE_LEN = 512
MAX_NAME_LEN = 256
MAX_ID_LEN = 32


# ---------------------------------------------------------------------------
# ctypes structure definitions matching C structs
# ---------------------------------------------------------------------------
class MovieEntry(ctypes.Structure):
    _fields_ = [
        ("id", ctypes.c_int),
        ("title", ctypes.c_char * MAX_TITLE_LEN),
        ("rating", ctypes.c_double),
        ("year", ctypes.c_int),
        ("genres", ctypes.c_char * MAX_TITLE_LEN),
        ("genre_ids", ctypes.c_int * 10),
        ("genre_count", ctypes.c_int),
        ("director_id", ctypes.c_int),
        ("director_name", ctypes.c_char * MAX_NAME_LEN),
        ("mood_score", ctypes.c_double),
    ]


class PersonEntry(ctypes.Structure):
    _fields_ = [
        ("id", ctypes.c_int),
        ("name", ctypes.c_char * MAX_NAME_LEN),
        ("avg_rating", ctypes.c_double),
        ("movie_count", ctypes.c_int),
    ]


class SearchResult(ctypes.Structure):
    _fields_ = [
        ("text", ctypes.c_char * MAX_TITLE_LEN),
        ("id", ctypes.c_int),
        ("type", ctypes.c_char * MAX_ID_LEN),
        ("score", ctypes.c_double),
    ]


class SimilarResult(ctypes.Structure):
    _fields_ = [
        ("movie_id", ctypes.c_int),
        ("title", ctypes.c_char * MAX_TITLE_LEN),
        ("distance", ctypes.c_int),
    ]


# ---------------------------------------------------------------------------
# Library loader helper
# ---------------------------------------------------------------------------
def _find_library():
    """Attempt to locate the compiled CineMood shared library."""
    system = platform.system()
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    c_dir = os.path.join(project_root, "c_structs")

    if system == "Windows":
        candidates = [
            os.path.join(c_dir, "cinemood.dll"),
            os.path.join(project_root, "cinemood.dll"),
        ]
    elif system == "Darwin":
        candidates = [
            os.path.join(c_dir, "cinemood.dylib"),
            os.path.join(project_root, "cinemood.dylib"),
        ]
    else:
        candidates = [
            os.path.join(c_dir, "cinemood.so"),
            os.path.join(project_root, "cinemood.so"),
        ]

    for path in candidates:
        if os.path.isfile(path):
            return path

    # Try system path
    found = ctypes.util.find_library("cinemood")
    return found


def _load_library():
    """Load the shared library and configure function signatures."""
    path = _find_library()
    if path is None:
        return None

    try:
        lib = ctypes.CDLL(path)
    except OSError as exc:
        logger.warning("Failed to load C library at %s: %s", path, exc)
        return None

    # ---- Hash table ----
    lib.ht_create.argtypes = [ctypes.c_int]
    lib.ht_create.restype = ctypes.c_void_p

    lib.ht_insert_movie.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p,
        ctypes.c_double, ctypes.c_int, ctypes.c_char_p,
    ]
    lib.ht_insert_movie.restype = None

    lib.ht_insert_person.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p,
        ctypes.c_double, ctypes.c_int,
    ]
    lib.ht_insert_person.restype = None

    lib.ht_search_by_id.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(MovieEntry),
    ]
    lib.ht_search_by_id.restype = ctypes.c_int

    lib.ht_search_person_by_id.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(PersonEntry),
    ]
    lib.ht_search_person_by_id.restype = ctypes.c_int

    lib.ht_destroy.argtypes = [ctypes.c_void_p]
    lib.ht_destroy.restype = None

    lib.ht_size.argtypes = [ctypes.c_void_p]
    lib.ht_size.restype = ctypes.c_int

    lib.ht_get_stats.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_double),
    ]
    lib.ht_get_stats.restype = None

    # Trie and graph/heap functions — bind only if they exist
    _try_bind_trie(lib)
    _try_bind_graph(lib)
    _try_bind_heap(lib)

    logger.info("C library loaded from %s", path)
    return lib


def _try_bind_trie(lib):
    """Attempt to bind trie functions if they exist in the library."""
    try:
        lib.trie_create.argtypes = []
        lib.trie_create.restype = ctypes.c_void_p

        lib.trie_insert.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_double]
        lib.trie_insert.restype = None

        lib.trie_autocomplete.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p,
            ctypes.POINTER(SearchResult), ctypes.c_int,
        ]
        lib.trie_autocomplete.restype = ctypes.c_int

        lib.trie_destroy.argtypes = [ctypes.c_void_p]
        lib.trie_destroy.restype = None
    except AttributeError:
        logger.debug("Trie functions not found in C library")


def _try_bind_graph(lib):
    """Attempt to bind graph BFS functions."""
    try:
        lib.graph_create.argtypes = [ctypes.c_int]
        lib.graph_create.restype = ctypes.c_void_p

        # graph_add_edge(Graph* g, int movie_id1, int movie_id2, int weight)
        lib.graph_add_edge.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        lib.graph_add_edge.restype = None

        lib.graph_bfs_similar.argtypes = [
            ctypes.c_void_p, ctypes.c_int,
            ctypes.POINTER(SimilarResult), ctypes.c_int,
        ]
        lib.graph_bfs_similar.restype = ctypes.c_int

        lib.graph_node_count.argtypes = [ctypes.c_void_p]
        lib.graph_node_count.restype = ctypes.c_int

        lib.graph_edge_count.argtypes = [ctypes.c_void_p]
        lib.graph_edge_count.restype = ctypes.c_int

        lib.graph_destroy.argtypes = [ctypes.c_void_p]
        lib.graph_destroy.restype = None
    except AttributeError:
        logger.debug("Graph functions not found in C library")


def _try_bind_heap(lib):
    """Attempt to bind heap functions."""
    try:
        lib.heap_create.argtypes = [ctypes.c_int]
        lib.heap_create.restype = ctypes.c_void_p

        # heap_insert(Heap* h, int id, const char* title, double score, int year, const char* extra)
        lib.heap_insert.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p,
            ctypes.c_double, ctypes.c_int, ctypes.c_char_p,
        ]
        lib.heap_insert.restype = None

        # heap_extract_max(Heap* h, int* id, char* title, double* score, int* year, char* extra) -> int
        lib.heap_extract_max.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_int),
            ctypes.c_char_p, ctypes.POINTER(ctypes.c_double),
            ctypes.POINTER(ctypes.c_int), ctypes.c_char_p,
        ]
        lib.heap_extract_max.restype = ctypes.c_int

        lib.heap_size.argtypes = [ctypes.c_void_p]
        lib.heap_size.restype = ctypes.c_int

        lib.heap_destroy.argtypes = [ctypes.c_void_p]
        lib.heap_destroy.restype = None
    except AttributeError:
        logger.debug("Heap functions not found in C library")


# ---------------------------------------------------------------------------
# High-level engine class
# ---------------------------------------------------------------------------
class CinemoodEngine:
    """
    High-level Python API for the CineMood C data structures.

    Falls back to Python dict/list implementations when the C library
    is unavailable. Timing information is always included in results.
    """

    def __init__(self):
        self._lib = _load_library()
        self._using_c = self._lib is not None

        # C handles
        self._ht = None
        self._trie = None
        self._graph = None

        # Python fallback stores
        self._py_movies = {}
        self._py_people = {}
        self._py_titles = []  # (title_lower, id, type, score)
        self._py_edges = {}   # movie_id -> set of similar movie_ids

        # Operation counters
        self._op_counts = {
            "ht_inserts": 0, "ht_lookups": 0,
            "trie_inserts": 0, "trie_searches": 0,
            "graph_edges": 0, "graph_bfs": 0,
            "heap_ops": 0,
        }

        if self._using_c:
            try:
                self._ht = self._lib.ht_create(10007)
            except Exception:
                self._using_c = False
                logger.warning("Failed to initialise C hash table, falling back to Python")

            try:
                self._trie = self._lib.trie_create()
            except (AttributeError, Exception):
                self._trie = None
                logger.debug("C trie not available")

            try:
                self._graph = self._lib.graph_create(50000)
            except (AttributeError, Exception):
                self._graph = None
                logger.debug("C graph not available")

        if not self._using_c:
            logger.warning("C library NOT loaded — using Python fallbacks")

    @property
    def is_c_loaded(self):
        return self._using_c

    # ------------------------------------------------------------------
    # Loading data
    # ------------------------------------------------------------------
    def load_movies(self, movies_list):
        """
        Insert movies into hash table, trie, and prepare graph edges.

        movies_list: list of dicts with keys id, title, rating, year, genres
        """
        for m in movies_list:
            mid = m.get("id", 0)
            title = m.get("title", "")
            rating = m.get("rating", 0.0)
            year = m.get("year", 0)
            genres = m.get("genres", "")

            if self._using_c and self._ht:
                self._lib.ht_insert_movie(
                    self._ht, mid,
                    title.encode("utf-8", errors="replace"),
                    rating, year,
                    genres.encode("utf-8", errors="replace"),
                )
            else:
                self._py_movies[mid] = {
                    "id": mid, "title": title, "rating": rating,
                    "year": year, "genres": genres,
                }
            self._op_counts["ht_inserts"] += 1

            # Trie
            if self._using_c and self._trie:
                try:
                    self._lib.trie_insert(
                        self._trie,
                        title.encode("utf-8", errors="replace"),
                        mid,
                        b"movie",
                        rating,
                    )
                    self._op_counts["trie_inserts"] += 1
                except Exception:
                    pass
            else:
                self._py_titles.append((title.lower(), mid, "movie", rating))
                self._op_counts["trie_inserts"] += 1

    def load_people(self, people_list):
        """
        Insert people into hash table and trie.

        people_list: list of dicts with keys id, name, avg_rating, movie_count
        """
        for p in people_list:
            pid = p.get("id", 0)
            name = p.get("name", "")
            avg_rating = p.get("avg_rating", 0.0)
            movie_count = p.get("movie_count", 0)

            if self._using_c and self._ht:
                self._lib.ht_insert_person(
                    self._ht, pid,
                    name.encode("utf-8", errors="replace"),
                    avg_rating, movie_count,
                )
            else:
                self._py_people[pid] = {
                    "id": pid, "name": name,
                    "avg_rating": avg_rating, "movie_count": movie_count,
                }
            self._op_counts["ht_inserts"] += 1

            # Trie
            if self._using_c and self._trie:
                try:
                    self._lib.trie_insert(
                        self._trie,
                        name.encode("utf-8", errors="replace"),
                        pid,
                        b"person",
                        avg_rating,
                    )
                    self._op_counts["trie_inserts"] += 1
                except Exception:
                    pass
            else:
                self._py_titles.append((name.lower(), pid, "person", avg_rating))
                self._op_counts["trie_inserts"] += 1

    def add_graph_edge(self, id1, id2, weight=1):
        """Add an edge between two movies in the similarity graph."""
        if self._using_c and self._graph:
            try:
                self._lib.graph_add_edge(self._graph, id1, id2, weight)
            except Exception:
                self._py_edges.setdefault(id1, set()).add(id2)
                self._py_edges.setdefault(id2, set()).add(id1)
        else:
            self._py_edges.setdefault(id1, set()).add(id2)
            self._py_edges.setdefault(id2, set()).add(id1)
        self._op_counts["graph_edges"] += 1

    # ------------------------------------------------------------------
    # Autocomplete
    # ------------------------------------------------------------------
    def autocomplete(self, prefix, max_results=10):
        """Return autocomplete results plus timing info."""
        start = time.perf_counter()
        self._op_counts["trie_searches"] += 1

        results = []

        if self._using_c and self._trie:
            try:
                buf = (SearchResult * max_results)()
                count = self._lib.trie_autocomplete(
                    self._trie, prefix.encode("utf-8", errors="replace"),
                    buf, max_results,
                )
                for i in range(count):
                    results.append({
                        "text": buf[i].text.decode("utf-8", errors="replace"),
                        "id": buf[i].id,
                        "type": buf[i].type.decode("utf-8", errors="replace"),
                        "score": buf[i].score,
                    })
            except Exception as exc:
                logger.error("C trie autocomplete failed: %s", exc)
                results = self._py_autocomplete(prefix, max_results)
        else:
            results = self._py_autocomplete(prefix, max_results)

        elapsed = time.perf_counter() - start
        return {
            "results": results,
            "timing_ms": round(elapsed * 1000, 3),
            "engine": "c" if (self._using_c and self._trie) else "python",
        }

    def _py_autocomplete(self, prefix, max_results):
        """Pure-Python fallback for autocomplete."""
        prefix_lower = prefix.lower()
        matches = [
            {"text": title_orig, "id": tid, "type": ttype, "score": score}
            for title_orig, tid, ttype, score in self._py_titles
            if title_orig.startswith(prefix_lower)
        ]
        # Also partial match
        if len(matches) < max_results:
            partial = [
                {"text": title_orig, "id": tid, "type": ttype, "score": score}
                for title_orig, tid, ttype, score in self._py_titles
                if prefix_lower in title_orig and not title_orig.startswith(prefix_lower)
            ]
            matches.extend(partial)
        matches.sort(key=lambda x: x["score"], reverse=True)
        return matches[:max_results]

    # ------------------------------------------------------------------
    # Lookup
    # ------------------------------------------------------------------
    def lookup_movie(self, movie_id):
        """Lookup a movie by ID. Returns result + timing."""
        start = time.perf_counter()
        self._op_counts["ht_lookups"] += 1
        result = None

        if self._using_c and self._ht:
            entry = MovieEntry()
            found = self._lib.ht_search_by_id(self._ht, movie_id, ctypes.byref(entry))
            if found:
                result = {
                    "id": entry.id,
                    "title": entry.title.decode("utf-8", errors="replace"),
                    "rating": entry.rating,
                    "year": entry.year,
                    "genres": entry.genres.decode("utf-8", errors="replace"),
                }
        else:
            result = self._py_movies.get(movie_id)

        elapsed = time.perf_counter() - start
        return {
            "result": result,
            "timing_ms": round(elapsed * 1000, 3),
            "engine": "c" if self._using_c else "python",
        }

    def lookup_person(self, person_id):
        """Lookup a person by ID. Returns result + timing."""
        start = time.perf_counter()
        self._op_counts["ht_lookups"] += 1
        result = None

        if self._using_c and self._ht:
            entry = PersonEntry()
            found = self._lib.ht_search_person_by_id(self._ht, person_id, ctypes.byref(entry))
            if found:
                result = {
                    "id": entry.id,
                    "name": entry.name.decode("utf-8", errors="replace"),
                    "avg_rating": entry.avg_rating,
                    "movie_count": entry.movie_count,
                }
        else:
            result = self._py_people.get(person_id)

        elapsed = time.perf_counter() - start
        return {
            "result": result,
            "timing_ms": round(elapsed * 1000, 3),
            "engine": "c" if self._using_c else "python",
        }

    # ------------------------------------------------------------------
    # Ranking (heap)
    # ------------------------------------------------------------------
    def rank_by_score(self, items, n=25):
        """
        Rank items by score using a max-heap. Returns top n.

        items: list of dicts with keys: id, score, title
        """
        start = time.perf_counter()
        self._op_counts["heap_ops"] += 1
        ranked = []

        if self._using_c:
            try:
                heap = self._lib.heap_create(len(items) + 1)
                for item in items:
                    title = item.get("title", "")
                    self._lib.heap_insert(
                        heap, item["id"],
                        title.encode("utf-8", errors="replace"),
                        item.get("score", 0.0),
                        item.get("year", 0),
                        b"",
                    )

                extracted = 0
                while extracted < n:
                    out_id = ctypes.c_int()
                    out_title = ctypes.create_string_buffer(MAX_TITLE_LEN)
                    out_score = ctypes.c_double()
                    out_year = ctypes.c_int()
                    out_extra = ctypes.create_string_buffer(MAX_TITLE_LEN)
                    ok = self._lib.heap_extract_max(
                        heap, ctypes.byref(out_id), out_title,
                        ctypes.byref(out_score), ctypes.byref(out_year), out_extra,
                    )
                    if not ok:
                        break
                    ranked.append({
                        "id": out_id.value,
                        "score": out_score.value,
                        "title": out_title.value.decode("utf-8", errors="replace"),
                        "year": out_year.value,
                        "rank": extracted + 1,
                    })
                    extracted += 1

                self._lib.heap_destroy(heap)
                engine = "c"
            except (AttributeError, Exception) as exc:
                logger.debug("C heap unavailable, using Python sort: %s", exc)
                ranked = self._py_rank(items, n)
                engine = "python"
        else:
            ranked = self._py_rank(items, n)
            engine = "python"

        elapsed = time.perf_counter() - start
        return {
            "ranked": ranked,
            "timing_ms": round(elapsed * 1000, 3),
            "engine": engine,
        }

    def _py_rank(self, items, n):
        """Python fallback: simple sort."""
        sorted_items = sorted(items, key=lambda x: x.get("score", 0), reverse=True)
        return [
            {"id": it["id"], "score": it.get("score", 0),
             "title": it.get("title", ""), "rank": i + 1}
            for i, it in enumerate(sorted_items[:n])
        ]

    # ------------------------------------------------------------------
    # Graph BFS — find similar movies
    # ------------------------------------------------------------------
    def find_similar(self, movie_id, max_results=10):
        """BFS from movie_id to find similar movies."""
        start = time.perf_counter()
        self._op_counts["graph_bfs"] += 1
        results = []
        nodes_visited = 0

        if self._using_c and self._graph:
            try:
                buf = (SimilarResult * max_results)()
                count = self._lib.graph_bfs_similar(self._graph, movie_id, buf, max_results)
                for i in range(count):
                    results.append({
                        "movie_id": buf[i].movie_id,
                        "title": buf[i].title.decode("utf-8", errors="replace"),
                        "distance": buf[i].distance,
                    })
                nodes_visited = count
                engine = "c"
            except (AttributeError, Exception) as exc:
                logger.debug("C graph BFS unavailable: %s", exc)
                results, nodes_visited = self._py_bfs(movie_id, max_results)
                engine = "python"
        else:
            results, nodes_visited = self._py_bfs(movie_id, max_results)
            engine = "python"

        elapsed = time.perf_counter() - start
        return {
            "results": results,
            "timing_ms": round(elapsed * 1000, 3),
            "engine": engine,
            "nodes_visited": nodes_visited,
        }

    def _py_bfs(self, movie_id, max_results):
        """Python fallback BFS on the adjacency dict."""
        if movie_id not in self._py_edges:
            return [], 0

        visited = {movie_id}
        queue = [(movie_id, 0)]
        results = []
        head = 0
        nodes_visited = 0

        while head < len(queue) and len(results) < max_results:
            current, dist = queue[head]
            head += 1
            nodes_visited += 1

            if dist > 0:
                title = ""
                movie = self._py_movies.get(current)
                if movie:
                    title = movie.get("title", "")
                results.append({
                    "movie_id": current,
                    "title": title,
                    "distance": dist,
                })

            for neighbour in self._py_edges.get(current, set()):
                if neighbour not in visited:
                    visited.add(neighbour)
                    queue.append((neighbour, dist + 1))

        return results, nodes_visited

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------
    def get_stats(self):
        """Return statistics about all data structures."""
        stats = {
            "c_loaded": self._using_c,
            "operations": dict(self._op_counts),
        }

        if self._using_c and self._ht:
            num_entries = ctypes.c_int()
            num_buckets = ctypes.c_int()
            max_chain = ctypes.c_int()
            load_factor = ctypes.c_double()
            self._lib.ht_get_stats(
                self._ht,
                ctypes.byref(num_entries),
                ctypes.byref(num_buckets),
                ctypes.byref(max_chain),
                ctypes.byref(load_factor),
            )
            stats["hash_table"] = {
                "entries": num_entries.value,
                "buckets": num_buckets.value,
                "max_chain_length": max_chain.value,
                "load_factor": round(load_factor.value, 4),
            }
        else:
            total = len(self._py_movies) + len(self._py_people)
            stats["hash_table"] = {
                "entries": total,
                "buckets": "N/A (Python dict)",
                "max_chain_length": "N/A",
                "load_factor": "N/A",
            }

        stats["trie"] = {
            "entries": self._op_counts["trie_inserts"],
            "engine": "c" if (self._using_c and self._trie) else "python",
        }

        stats["graph"] = {
            "edges": self._op_counts["graph_edges"],
            "engine": "c" if (self._using_c and self._graph) else "python",
        }

        return stats

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------
    def destroy(self):
        """Free all C-allocated memory."""
        if self._using_c:
            if self._ht:
                try:
                    self._lib.ht_destroy(self._ht)
                except Exception:
                    pass
                self._ht = None
            if self._trie:
                try:
                    self._lib.trie_destroy(self._trie)
                except Exception:
                    pass
                self._trie = None
            if self._graph:
                try:
                    self._lib.graph_destroy(self._graph)
                except Exception:
                    pass
                self._graph = None

    def __del__(self):
        self.destroy()
