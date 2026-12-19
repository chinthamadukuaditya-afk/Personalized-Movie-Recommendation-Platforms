/*
 * hashtable.c — Hash table implementation with separate chaining
 *
 * Uses the classic djb2 hash function by Daniel J. Bernstein.
 * Collisions are resolved via linked-list chaining at each bucket.
 *
 * Average-case complexity for insert/lookup: O(1)
 * Worst-case (all keys hash to one bucket):  O(n)
 */

#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include "hashtable.h"

/* ---------------------------------------------------------------------------
 * djb2_hash — compute a hash from an integer key.
 *
 * We convert the int to its string representation and apply djb2.
 * Time complexity: O(d) where d is the number of digits (effectively O(1)
 * since int has at most 10 digits).
 * --------------------------------------------------------------------------- */
static unsigned int djb2_hash(int key) {
    unsigned long hash = 5381;
    /* Mix all 4 bytes of the int into the hash */
    unsigned char* bytes = (unsigned char*)&key;
    for (int i = 0; i < (int)sizeof(int); i++) {
        hash = ((hash << 5) + hash) + bytes[i];  /* hash * 33 + byte */
    }
    return (unsigned int)hash;
}

/* ---------------------------------------------------------------------------
 * ht_create — allocate a new hash table with `capacity` buckets.
 *
 * Time complexity: O(capacity) for calloc zeroing.
 * --------------------------------------------------------------------------- */
EXPORT HashTable* ht_create(int capacity) {
    if (capacity <= 0) capacity = 1024;  /* sensible default */

    HashTable* ht = (HashTable*)malloc(sizeof(HashTable));
    if (!ht) return NULL;

    ht->buckets = (HTNode**)calloc((size_t)capacity, sizeof(HTNode*));
    if (!ht->buckets) {
        free(ht);
        return NULL;
    }

    ht->capacity = capacity;
    ht->size     = 0;
    return ht;
}

/* ---------------------------------------------------------------------------
 * ht_insert_movie — insert a movie record keyed by its integer ID.
 *
 * Time complexity: O(1) average case (hash + prepend to chain).
 * Duplicate keys are allowed (latest insert shadows older ones on search).
 * --------------------------------------------------------------------------- */
EXPORT void ht_insert_movie(HashTable* ht, int id, const char* title,
                            double rating, int year, const char* genres) {
    if (!ht) return;

    unsigned int idx = djb2_hash(id) % (unsigned int)ht->capacity;

    /* Allocate a new chain node */
    HTNode* node = (HTNode*)malloc(sizeof(HTNode));
    if (!node) return;

    node->key        = id;
    node->entry_type = HT_TYPE_MOVIE;

    /* Populate the movie data */
    MovieEntry* m = &node->data.movie;
    m->id     = id;
    m->rating = rating;
    m->year   = year;
    m->genre_count  = 0;
    m->director_id  = 0;
    m->mood_score   = 0.0;

    /* Safe string copies */
    strncpy(m->title, title ? title : "", MAX_TITLE_LEN - 1);
    m->title[MAX_TITLE_LEN - 1] = '\0';

    strncpy(m->genres, genres ? genres : "", MAX_TITLE_LEN - 1);
    m->genres[MAX_TITLE_LEN - 1] = '\0';

    memset(m->director_name, 0, MAX_NAME_LEN);
    memset(m->genre_ids, 0, sizeof(m->genre_ids));

    /* Prepend to the chain at bucket[idx] — O(1) */
    node->next      = ht->buckets[idx];
    ht->buckets[idx] = node;
    ht->size++;
}

/* ---------------------------------------------------------------------------
 * ht_insert_person — insert a person record keyed by its integer ID.
 *
 * Time complexity: O(1) average case.
 * --------------------------------------------------------------------------- */
EXPORT void ht_insert_person(HashTable* ht, int id, const char* name,
                             double avg_rating, int movie_count) {
    if (!ht) return;

    unsigned int idx = djb2_hash(id) % (unsigned int)ht->capacity;

    HTNode* node = (HTNode*)malloc(sizeof(HTNode));
    if (!node) return;

    node->key        = id;
    node->entry_type = HT_TYPE_PERSON;

    PersonEntry* p = &node->data.person;
    p->id          = id;
    p->avg_rating  = avg_rating;
    p->movie_count = movie_count;

    strncpy(p->name, name ? name : "", MAX_NAME_LEN - 1);
    p->name[MAX_NAME_LEN - 1] = '\0';

    node->next       = ht->buckets[idx];
    ht->buckets[idx] = node;
    ht->size++;
}

/* ---------------------------------------------------------------------------
 * ht_search_by_id — look up a movie by integer ID.
 *
 * Time complexity: O(1) average, O(n) worst case (long chain).
 * Returns 1 if found and copies data into *result; returns 0 otherwise.
 * --------------------------------------------------------------------------- */
EXPORT int ht_search_by_id(HashTable* ht, int id, MovieEntry* result) {
    if (!ht || !result) return 0;

    unsigned int idx = djb2_hash(id) % (unsigned int)ht->capacity;

    /* Walk the chain at this bucket */
    for (HTNode* cur = ht->buckets[idx]; cur != NULL; cur = cur->next) {
        if (cur->key == id && cur->entry_type == HT_TYPE_MOVIE) {
            *result = cur->data.movie;  /* struct copy */
            return 1;
        }
    }
    return 0;
}

/* ---------------------------------------------------------------------------
 * ht_search_person_by_id — look up a person by integer ID.
 *
 * Time complexity: O(1) average, O(n) worst case.
 * Returns 1 if found, 0 otherwise.
 * --------------------------------------------------------------------------- */
EXPORT int ht_search_person_by_id(HashTable* ht, int id, PersonEntry* result) {
    if (!ht || !result) return 0;

    unsigned int idx = djb2_hash(id) % (unsigned int)ht->capacity;

    for (HTNode* cur = ht->buckets[idx]; cur != NULL; cur = cur->next) {
        if (cur->key == id && cur->entry_type == HT_TYPE_PERSON) {
            *result = cur->data.person;
            return 1;
        }
    }
    return 0;
}

/* ---------------------------------------------------------------------------
 * ht_destroy — free all nodes and the hash table itself.
 *
 * Time complexity: O(n + capacity) — visit every bucket and every node.
 * --------------------------------------------------------------------------- */
EXPORT void ht_destroy(HashTable* ht) {
    if (!ht) return;

    for (int i = 0; i < ht->capacity; i++) {
        HTNode* cur = ht->buckets[i];
        while (cur) {
            HTNode* tmp = cur;
            cur = cur->next;
            free(tmp);
        }
    }
    free(ht->buckets);
    free(ht);
}

/* ---------------------------------------------------------------------------
 * ht_size — return the number of entries stored.
 *
 * Time complexity: O(1).
 * --------------------------------------------------------------------------- */
EXPORT int ht_size(HashTable* ht) {
    if (!ht) return 0;
    return ht->size;
}

/* ---------------------------------------------------------------------------
 * ht_get_stats — compute hash table statistics for the dashboard.
 *
 * Fills in:
 *   num_entries    Total entries stored
 *   num_buckets    Number of buckets (capacity)
 *   max_chain_len  Length of the longest chain (worst bucket)
 *   load_factor    size / capacity
 *
 * Time complexity: O(capacity) — must scan every bucket header to find
 *                  the longest chain.
 * --------------------------------------------------------------------------- */
EXPORT void ht_get_stats(HashTable* ht, int* num_entries, int* num_buckets,
                         int* max_chain_len, double* load_factor) {
    if (!ht) return;

    if (num_entries)  *num_entries  = ht->size;
    if (num_buckets)  *num_buckets  = ht->capacity;

    /* Find the longest chain */
    int max_len = 0;
    for (int i = 0; i < ht->capacity; i++) {
        int chain_len = 0;
        for (HTNode* cur = ht->buckets[i]; cur != NULL; cur = cur->next) {
            chain_len++;
        }
        if (chain_len > max_len) {
            max_len = chain_len;
        }
    }

    if (max_chain_len) *max_chain_len = max_len;
    if (load_factor)   *load_factor   = (ht->capacity > 0)
                                        ? (double)ht->size / (double)ht->capacity
                                        : 0.0;
}
