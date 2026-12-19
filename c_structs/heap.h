/*
 * heap.h — Max-heap / priority queue for CineMood
 *
 * Binary max-heap ordered by a double score field.
 * Used for ranking movies by mood score, rating, or relevance.
 */

#ifndef CINEMOOD_HEAP_H
#define CINEMOOD_HEAP_H

#include "common.h"

/* ---------------------------------------------------------------------------
 * HeapItem — a single element in the heap.
 *
 * Fields:
 *   id     Movie or person ID
 *   title  Display title
 *   score  The key used for heap ordering (higher = higher priority)
 *   year   Release year (auxiliary data)
 *   extra  Extra string data (e.g., genres, director name)
 * --------------------------------------------------------------------------- */
typedef struct {
    int    id;
    char   title[MAX_TITLE_LEN];
    double score;
    int    year;
    char   extra[MAX_TITLE_LEN];
} HeapItem;

/* ---------------------------------------------------------------------------
 * Heap — binary max-heap container.
 *
 * Fields:
 *   items     Dynamic array of HeapItem
 *   size      Current number of items in the heap
 *   capacity  Maximum number of items before reallocation is needed
 * --------------------------------------------------------------------------- */
typedef struct {
    HeapItem* items;
    int       size;
    int       capacity;
} Heap;

/* ---------------------------------------------------------------------------
 * Public API
 * --------------------------------------------------------------------------- */

/* Create a new max-heap with given initial capacity. O(1). */
EXPORT Heap* heap_create(int capacity);

/* Insert an item into the heap. O(log n) due to sift-up. */
EXPORT void heap_insert(Heap* h, int id, const char* title,
                        double score, int year, const char* extra);

/* Extract the maximum-score item. O(log n) due to sift-down.
 * Returns 1 on success, 0 if heap is empty. */
EXPORT int heap_extract_max(Heap* h, int* id, char* title,
                            double* score, int* year, char* extra);

/* Peek at the maximum-score item without removing it. O(1).
 * Returns 1 on success, 0 if heap is empty. */
EXPORT int heap_peek(Heap* h, int* id, char* title, double* score);

/* Return current number of items. O(1). */
EXPORT int heap_size(Heap* h);

/* Free the heap. O(1). */
EXPORT void heap_destroy(Heap* h);

/* Extract the top n items in descending score order. O(n log n).
 * Returns actual number extracted (may be less than n if heap is small). */
EXPORT int heap_extract_top_n(Heap* h, int n, int* ids,
                              char titles[][512], double* scores, int* years);

#endif /* CINEMOOD_HEAP_H */
