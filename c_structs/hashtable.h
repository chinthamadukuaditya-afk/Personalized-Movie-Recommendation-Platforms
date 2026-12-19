/*
 * hashtable.h — Hash table with separate chaining for CineMood
 *
 * Provides O(1) average-case insert and lookup for movie and person records.
 * Uses the djb2 hash function and linked-list chaining for collision resolution.
 */

#ifndef CINEMOOD_HASHTABLE_H
#define CINEMOOD_HASHTABLE_H

#include "common.h"

/* ---------------------------------------------------------------------------
 * Internal node types — distinguish movie entries from person entries
 * stored in the same hash table infrastructure.
 * --------------------------------------------------------------------------- */
#define HT_TYPE_MOVIE  0
#define HT_TYPE_PERSON 1

/* ---------------------------------------------------------------------------
 * HTNode — a single node in a hash chain (linked list bucket).
 * --------------------------------------------------------------------------- */
typedef struct HTNode {
    int    key;            /* The integer ID used as the hash key          */
    int    entry_type;     /* HT_TYPE_MOVIE or HT_TYPE_PERSON             */
    union {
        MovieEntry  movie;
        PersonEntry person;
    } data;
    struct HTNode* next;   /* Pointer to next node in the chain (or NULL)  */
} HTNode;

/* ---------------------------------------------------------------------------
 * HashTable — the top-level hash table structure.
 *
 * Fields:
 *   buckets   Array of pointers to chain heads (NULL = empty bucket)
 *   capacity  Number of buckets
 *   size      Total number of entries stored
 * --------------------------------------------------------------------------- */
typedef struct {
    HTNode** buckets;
    int      capacity;
    int      size;
} HashTable;

/* ---------------------------------------------------------------------------
 * Public API — all functions are EXPORT for shared library use with ctypes.
 * --------------------------------------------------------------------------- */

/* Create a new hash table with the given bucket count.
 * Time complexity: O(capacity) for allocation + zeroing.                      */
EXPORT HashTable* ht_create(int capacity);

/* Insert a movie record. O(1) average case.                                   */
EXPORT void ht_insert_movie(HashTable* ht, int id, const char* title,
                            double rating, int year, const char* genres);

/* Insert a person record. O(1) average case.                                  */
EXPORT void ht_insert_person(HashTable* ht, int id, const char* name,
                             double avg_rating, int movie_count);

/* Search for a movie by integer ID. O(1) average case.
 * Returns 1 if found (result populated), 0 if not found.                      */
EXPORT int ht_search_by_id(HashTable* ht, int id, MovieEntry* result);

/* Search for a person by integer ID. O(1) average case.
 * Returns 1 if found (result populated), 0 if not found.                      */
EXPORT int ht_search_person_by_id(HashTable* ht, int id, PersonEntry* result);

/* Destroy the hash table and free all memory. O(n + capacity).                */
EXPORT void ht_destroy(HashTable* ht);

/* Return the number of entries in the table. O(1).                            */
EXPORT int ht_size(HashTable* ht);

/* Gather statistics for the "Powered by C" dashboard panel.
 * Fills in entry count, bucket count, longest chain, and load factor. O(capacity). */
EXPORT void ht_get_stats(HashTable* ht, int* num_entries, int* num_buckets,
                         int* max_chain_len, double* load_factor);

#endif /* CINEMOOD_HASHTABLE_H */
