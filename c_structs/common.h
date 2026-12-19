/*
 * common.h — Shared types and macros for CineMood C data structures
 *
 * This header defines the EXPORT macro for cross-platform shared library
 * symbol visibility, maximum buffer lengths, and the core data structures
 * used throughout the CineMood system.
 */

#ifndef CINEMOOD_COMMON_H
#define CINEMOOD_COMMON_H

/* ---------------------------------------------------------------------------
 * EXPORT macro — marks functions for shared library export.
 * On Windows, uses __declspec(dllexport) so ctypes can find the symbol.
 * On other platforms, it's a no-op (symbols are exported by default with -fPIC).
 * --------------------------------------------------------------------------- */
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

/* ---------------------------------------------------------------------------
 * Buffer size constants
 * --------------------------------------------------------------------------- */
#define MAX_TITLE_LEN 512   /* Maximum length for movie titles and text fields */
#define MAX_NAME_LEN  256   /* Maximum length for person names                */
#define MAX_ID_LEN     32   /* Maximum length for string-form IDs             */

/* ---------------------------------------------------------------------------
 * MovieEntry — represents a single movie record in the hash table.
 *
 * Fields:
 *   id            Unique integer identifier for the movie
 *   title         Movie title (null-terminated string)
 *   rating        Average user rating (e.g. 7.5)
 *   year          Release year
 *   genres        Comma-separated genre string (e.g. "Action,Drama")
 *   genre_ids     Array of up to 10 genre integer IDs
 *   genre_count   Number of valid entries in genre_ids
 *   director_id   Integer ID of the director
 *   director_name Name of the director
 *   mood_score    Computed mood compatibility score
 * --------------------------------------------------------------------------- */
typedef struct {
    int    id;
    char   title[MAX_TITLE_LEN];
    double rating;
    int    year;
    char   genres[MAX_TITLE_LEN];
    int    genre_ids[10];
    int    genre_count;
    int    director_id;
    char   director_name[MAX_NAME_LEN];
    double mood_score;
} MovieEntry;

/* ---------------------------------------------------------------------------
 * PersonEntry — represents a director or actor record.
 *
 * Fields:
 *   id          Unique integer identifier
 *   name        Person's name
 *   avg_rating  Average rating across their filmography
 *   movie_count Number of movies associated with this person
 * --------------------------------------------------------------------------- */
typedef struct {
    int    id;
    char   name[MAX_NAME_LEN];
    double avg_rating;
    int    movie_count;
} PersonEntry;

/* ---------------------------------------------------------------------------
 * SearchResult — a single autocomplete / search result from the trie.
 *
 * Fields:
 *   text   Display text (movie title or person name)
 *   id     Associated integer ID
 *   type   "movie" or "person"
 *   score  Relevance or rating score (higher = better)
 * --------------------------------------------------------------------------- */
typedef struct {
    char   text[MAX_TITLE_LEN];
    int    id;
    char   type[MAX_ID_LEN];
    double score;
} SearchResult;

/* ---------------------------------------------------------------------------
 * SimilarResult — a single result from graph BFS similarity search.
 *
 * Fields:
 *   movie_id  ID of the similar movie
 *   title     Title of the similar movie
 *   distance  BFS distance from the source movie (1 = direct neighbor)
 * --------------------------------------------------------------------------- */
typedef struct {
    int  movie_id;
    char title[MAX_TITLE_LEN];
    int  distance;
} SimilarResult;

#endif /* CINEMOOD_COMMON_H */
