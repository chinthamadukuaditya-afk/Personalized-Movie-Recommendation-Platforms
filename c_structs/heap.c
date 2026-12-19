/*
 * heap.c — Binary max-heap implementation for CineMood
 *
 * A standard array-based binary max-heap where the root (index 0) always
 * holds the item with the highest score.
 *
 * Parent of i:       (i - 1) / 2
 * Left child of i:   2*i + 1
 * Right child of i:  2*i + 2
 */

#include <stdlib.h>
#include <string.h>
#include "heap.h"

/* ---------------------------------------------------------------------------
 * swap — swap two HeapItems in the array.
 *
 * Time complexity: O(1).
 * --------------------------------------------------------------------------- */
static void swap(HeapItem* a, HeapItem* b) {
    HeapItem tmp = *a;
    *a = *b;
    *b = tmp;
}

/* ---------------------------------------------------------------------------
 * sift_up — restore heap property after insertion at index `idx`.
 *
 * Repeatedly swaps the node with its parent while the node's score exceeds
 * its parent's score.
 *
 * Time complexity: O(log n) — at most height of the tree.
 * --------------------------------------------------------------------------- */
static void sift_up(Heap* h, int idx) {
    while (idx > 0) {
        int parent = (idx - 1) / 2;
        if (h->items[idx].score > h->items[parent].score) {
            swap(&h->items[idx], &h->items[parent]);
            idx = parent;
        } else {
            break;
        }
    }
}

/* ---------------------------------------------------------------------------
 * sift_down — restore heap property after removing the root.
 *
 * Repeatedly swaps the node with its larger child while the node's score is
 * less than a child's score.
 *
 * Time complexity: O(log n) — at most height of the tree.
 * --------------------------------------------------------------------------- */
static void sift_down(Heap* h, int idx) {
    int size = h->size;

    while (1) {
        int left    = 2 * idx + 1;
        int right   = 2 * idx + 2;
        int largest = idx;

        if (left < size && h->items[left].score > h->items[largest].score) {
            largest = left;
        }
        if (right < size && h->items[right].score > h->items[largest].score) {
            largest = right;
        }

        if (largest != idx) {
            swap(&h->items[idx], &h->items[largest]);
            idx = largest;
        } else {
            break;
        }
    }
}

/* ---------------------------------------------------------------------------
 * heap_create — allocate a new max-heap with given capacity.
 *
 * Time complexity: O(1) (just malloc/calloc of fixed size).
 * --------------------------------------------------------------------------- */
EXPORT Heap* heap_create(int capacity) {
    if (capacity <= 0) capacity = 256;

    Heap* h = (Heap*)malloc(sizeof(Heap));
    if (!h) return NULL;

    h->items = (HeapItem*)malloc(sizeof(HeapItem) * (size_t)capacity);
    if (!h->items) {
        free(h);
        return NULL;
    }

    h->size     = 0;
    h->capacity = capacity;
    return h;
}

/* ---------------------------------------------------------------------------
 * heap_insert — insert an item into the heap.
 *
 * If the heap is full, it doubles the capacity via realloc.
 *
 * Time complexity: O(log n) for sift-up. Amortized O(1) for realloc doubling.
 * --------------------------------------------------------------------------- */
EXPORT void heap_insert(Heap* h, int id, const char* title,
                        double score, int year, const char* extra) {
    if (!h) return;

    /* Grow if needed — amortized O(1) via doubling */
    if (h->size >= h->capacity) {
        int new_cap = h->capacity * 2;
        HeapItem* new_items = (HeapItem*)realloc(h->items,
                                                  sizeof(HeapItem) * (size_t)new_cap);
        if (!new_items) return;  /* allocation failure */
        h->items    = new_items;
        h->capacity = new_cap;
    }

    /* Place new item at the end of the array */
    HeapItem* item = &h->items[h->size];
    item->id    = id;
    item->score = score;
    item->year  = year;

    strncpy(item->title, title ? title : "", MAX_TITLE_LEN - 1);
    item->title[MAX_TITLE_LEN - 1] = '\0';

    strncpy(item->extra, extra ? extra : "", MAX_TITLE_LEN - 1);
    item->extra[MAX_TITLE_LEN - 1] = '\0';

    h->size++;

    /* Restore heap property — O(log n) */
    sift_up(h, h->size - 1);
}

/* ---------------------------------------------------------------------------
 * heap_extract_max — remove and return the highest-score item.
 *
 * Swaps root with last element, shrinks size, then sifts down.
 *
 * Time complexity: O(log n) for sift-down.
 * Returns 1 on success (output params filled), 0 if heap is empty.
 * --------------------------------------------------------------------------- */
EXPORT int heap_extract_max(Heap* h, int* id, char* title,
                            double* score, int* year, char* extra) {
    if (!h || h->size == 0) return 0;

    HeapItem* root = &h->items[0];

    /* Copy out the root item's data */
    if (id)    *id    = root->id;
    if (score) *score = root->score;
    if (year)  *year  = root->year;
    if (title) {
        strncpy(title, root->title, MAX_TITLE_LEN - 1);
        title[MAX_TITLE_LEN - 1] = '\0';
    }
    if (extra) {
        strncpy(extra, root->extra, MAX_TITLE_LEN - 1);
        extra[MAX_TITLE_LEN - 1] = '\0';
    }

    /* Move last element to root and shrink */
    h->items[0] = h->items[h->size - 1];
    h->size--;

    /* Restore heap property — O(log n) */
    if (h->size > 0) {
        sift_down(h, 0);
    }

    return 1;
}

/* ---------------------------------------------------------------------------
 * heap_peek — look at the highest-score item without removing it.
 *
 * Time complexity: O(1).
 * Returns 1 on success, 0 if heap is empty.
 * --------------------------------------------------------------------------- */
EXPORT int heap_peek(Heap* h, int* id, char* title, double* score) {
    if (!h || h->size == 0) return 0;

    HeapItem* root = &h->items[0];
    if (id)    *id    = root->id;
    if (score) *score = root->score;
    if (title) {
        strncpy(title, root->title, MAX_TITLE_LEN - 1);
        title[MAX_TITLE_LEN - 1] = '\0';
    }

    return 1;
}

/* ---------------------------------------------------------------------------
 * heap_size — return the current number of items in the heap.
 *
 * Time complexity: O(1).
 * --------------------------------------------------------------------------- */
EXPORT int heap_size(Heap* h) {
    if (!h) return 0;
    return h->size;
}

/* ---------------------------------------------------------------------------
 * heap_destroy — free the heap and its item array.
 *
 * Time complexity: O(1).
 * --------------------------------------------------------------------------- */
EXPORT void heap_destroy(Heap* h) {
    if (!h) return;
    free(h->items);
    free(h);
}

/* ---------------------------------------------------------------------------
 * heap_extract_top_n — extract the top n items in descending score order.
 *
 * Calls heap_extract_max n times, so each extraction is O(log n).
 *
 * Time complexity: O(n log N) where N is heap size at start.
 * Returns the actual number of items extracted (may be < n if heap is small).
 * --------------------------------------------------------------------------- */
EXPORT int heap_extract_top_n(Heap* h, int n, int* ids,
                              char titles[][512], double* scores, int* years) {
    if (!h) return 0;

    int count = 0;
    for (int i = 0; i < n && h->size > 0; i++) {
        int    out_id   = 0;
        double out_score = 0.0;
        int    out_year  = 0;
        char   out_title[MAX_TITLE_LEN] = {0};
        char   out_extra[MAX_TITLE_LEN] = {0};

        /* O(log N) per extraction */
        if (heap_extract_max(h, &out_id, out_title, &out_score,
                             &out_year, out_extra)) {
            if (ids)    ids[i]    = out_id;
            if (scores) scores[i] = out_score;
            if (years)  years[i]  = out_year;
            if (titles) {
                strncpy(titles[i], out_title, 511);
                titles[i][511] = '\0';
            }
            count++;
        } else {
            break;
        }
    }
    return count;
}
