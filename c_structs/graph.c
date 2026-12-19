/*
 * graph.c — Graph implementation with adjacency lists and BFS
 *
 * Uses a hash-and-linear-probe scheme to map arbitrary movie IDs to
 * internal slot indices.  Each slot holds a linked-list adjacency list.
 *
 * BFS returns similar movies ordered by distance from a source node.
 */

#include <stdlib.h>
#include <string.h>
#include "graph.h"

/* ---------------------------------------------------------------------------
 * find_or_create_slot — locate the internal index for a movie_id, creating
 * a new slot if necessary.
 *
 * Uses linear probing: hash(movie_id) % max_nodes, then scan forward.
 *
 * Time complexity: O(1) amortized with a reasonable load factor.
 * Returns: internal index, or -1 if the table is full.
 * --------------------------------------------------------------------------- */
static int find_or_create_slot(Graph* g, int movie_id) {
    if (!g || g->max_nodes <= 0) return -1;

    unsigned int hash = (unsigned int)movie_id;
    hash = ((hash >> 16) ^ hash) * 0x45d9f3b;
    hash = ((hash >> 16) ^ hash) * 0x45d9f3b;
    hash = (hash >> 16) ^ hash;

    int start = (int)(hash % (unsigned int)g->max_nodes);

    /* Linear probe from the starting position */
    for (int i = 0; i < g->max_nodes; i++) {
        int idx = (start + i) % g->max_nodes;

        if (!g->nodes[idx].in_use) {
            /* Empty slot — claim it for this movie_id */
            g->nodes[idx].movie_id = movie_id;
            g->nodes[idx].head     = NULL;
            g->nodes[idx].in_use   = 1;
            g->node_count++;
            return idx;
        }

        if (g->nodes[idx].movie_id == movie_id) {
            return idx;  /* Already exists */
        }
    }

    return -1;  /* Table full */
}

/* ---------------------------------------------------------------------------
 * find_slot — find the slot for an existing movie_id (no creation).
 *
 * Time complexity: O(1) amortized.
 * Returns: internal index, or -1 if not found.
 * --------------------------------------------------------------------------- */
static int find_slot(const Graph* g, int movie_id) {
    if (!g || g->max_nodes <= 0) return -1;

    unsigned int hash = (unsigned int)movie_id;
    hash = ((hash >> 16) ^ hash) * 0x45d9f3b;
    hash = ((hash >> 16) ^ hash) * 0x45d9f3b;
    hash = (hash >> 16) ^ hash;

    int start = (int)(hash % (unsigned int)g->max_nodes);

    for (int i = 0; i < g->max_nodes; i++) {
        int idx = (start + i) % g->max_nodes;

        if (!g->nodes[idx].in_use) {
            return -1;  /* Empty slot means not present */
        }

        if (g->nodes[idx].movie_id == movie_id) {
            return idx;
        }
    }

    return -1;
}

/* ---------------------------------------------------------------------------
 * graph_create — allocate a graph with capacity for max_nodes movies.
 *
 * Time complexity: O(max_nodes) for calloc zeroing.
 * --------------------------------------------------------------------------- */
EXPORT Graph* graph_create(int max_nodes) {
    if (max_nodes <= 0) max_nodes = 4096;

    Graph* g = (Graph*)malloc(sizeof(Graph));
    if (!g) return NULL;

    g->nodes = (GraphNode*)calloc((size_t)max_nodes, sizeof(GraphNode));
    if (!g->nodes) {
        free(g);
        return NULL;
    }

    g->max_nodes  = max_nodes;
    g->node_count = 0;
    g->edge_count = 0;
    return g;
}

/* ---------------------------------------------------------------------------
 * graph_add_edge — add an undirected weighted edge between two movies.
 *
 * Creates both directed edges (movie_id1→movie_id2 and movie_id2→movie_id1).
 * Each adjacency list node is prepended in O(1).
 *
 * Time complexity: O(1) amortized (two hash lookups + two list prepends).
 * --------------------------------------------------------------------------- */
EXPORT void graph_add_edge(Graph* g, int movie_id1, int movie_id2, int weight) {
    if (!g) return;

    int idx1 = find_or_create_slot(g, movie_id1);
    int idx2 = find_or_create_slot(g, movie_id2);

    if (idx1 < 0 || idx2 < 0) return;  /* table full */

    /* Add movie_id2 to movie_id1's adjacency list */
    AdjNode* edge1 = (AdjNode*)malloc(sizeof(AdjNode));
    if (!edge1) return;
    edge1->movie_id = movie_id2;
    edge1->weight   = weight;
    edge1->next     = g->nodes[idx1].head;
    g->nodes[idx1].head = edge1;

    /* Add movie_id1 to movie_id2's adjacency list */
    AdjNode* edge2 = (AdjNode*)malloc(sizeof(AdjNode));
    if (!edge2) return;
    edge2->movie_id = movie_id1;
    edge2->weight   = weight;
    edge2->next     = g->nodes[idx2].head;
    g->nodes[idx2].head = edge2;

    g->edge_count += 2;  /* two directed edges per undirected edge */
}

/* ---------------------------------------------------------------------------
 * BFS queue — simple circular queue of (slot_index, distance) pairs.
 * --------------------------------------------------------------------------- */
typedef struct {
    int slot_idx;
    int distance;
} BFSItem;

/* ---------------------------------------------------------------------------
 * graph_bfs_similar — BFS from source_id, collecting reachable movies.
 *
 * Returns up to max_results movies sorted by ascending distance.
 * The source itself is NOT included in the results.
 *
 * Algorithm:
 *   1. Find source slot.
 *   2. BFS using a circular queue and a visited array.
 *   3. Collect results in order of discovery (BFS guarantees non-decreasing
 *      distance).
 *
 * Time complexity: O(V + E) for the traversal, where V = node_count,
 *                  E = edge_count.
 * --------------------------------------------------------------------------- */
EXPORT int graph_bfs_similar(Graph* g, int source_id,
                             SimilarResult* results, int max_results) {
    if (!g || !results || max_results <= 0) return 0;

    int source_slot = find_slot(g, source_id);
    if (source_slot < 0) return 0;  /* source not in graph */

    /* Visited array — one entry per slot */
    int* visited = (int*)calloc((size_t)g->max_nodes, sizeof(int));
    if (!visited) return 0;

    /* BFS queue — allocate for worst case (all nodes) */
    BFSItem* queue = (BFSItem*)malloc(sizeof(BFSItem) * (size_t)g->max_nodes);
    if (!queue) {
        free(visited);
        return 0;
    }

    int q_front = 0;
    int q_back  = 0;

    /* Enqueue the source */
    visited[source_slot] = 1;
    queue[q_back].slot_idx = source_slot;
    queue[q_back].distance = 0;
    q_back++;

    int count = 0;

    /* BFS loop — O(V + E) */
    while (q_front < q_back && count < max_results) {
        BFSItem current = queue[q_front++];

        int cur_slot = current.slot_idx;
        int cur_dist = current.distance;

        /* Add to results (skip the source itself) */
        if (cur_dist > 0 && count < max_results) {
            results[count].movie_id = g->nodes[cur_slot].movie_id;
            results[count].distance = cur_dist;
            results[count].title[0] = '\0';  /* caller fills title via hash table */
            count++;
        }

        /* Explore neighbors */
        for (AdjNode* adj = g->nodes[cur_slot].head; adj != NULL; adj = adj->next) {
            int neighbor_slot = find_slot(g, adj->movie_id);
            if (neighbor_slot < 0) continue;

            if (!visited[neighbor_slot]) {
                visited[neighbor_slot] = 1;
                queue[q_back].slot_idx = neighbor_slot;
                queue[q_back].distance = cur_dist + 1;
                q_back++;
            }
        }
    }

    free(queue);
    free(visited);

    /* Results are already in BFS order (non-decreasing distance) because BFS
     * discovers closer nodes first. No additional sort is needed. */
    return count;
}

/* ---------------------------------------------------------------------------
 * graph_node_count — return the number of distinct movie nodes.
 *
 * Time complexity: O(1).
 * --------------------------------------------------------------------------- */
EXPORT int graph_node_count(Graph* g) {
    if (!g) return 0;
    return g->node_count;
}

/* ---------------------------------------------------------------------------
 * graph_edge_count — return the total number of directed edges.
 *
 * Each undirected edge counts as 2 directed edges.
 *
 * Time complexity: O(1).
 * --------------------------------------------------------------------------- */
EXPORT int graph_edge_count(Graph* g) {
    if (!g) return 0;
    return g->edge_count;
}

/* ---------------------------------------------------------------------------
 * graph_destroy — free all adjacency list nodes and the graph itself.
 *
 * Time complexity: O(V + E) — must traverse every adjacency list.
 * --------------------------------------------------------------------------- */
EXPORT void graph_destroy(Graph* g) {
    if (!g) return;

    for (int i = 0; i < g->max_nodes; i++) {
        AdjNode* cur = g->nodes[i].head;
        while (cur) {
            AdjNode* tmp = cur;
            cur = cur->next;
            free(tmp);
        }
    }

    free(g->nodes);
    free(g);
}

/* ---------------------------------------------------------------------------
 * graph_get_neighbors — retrieve the IDs of direct neighbors of a movie.
 *
 * Writes up to max_n neighbor IDs into the `neighbors` array.
 *
 * Time complexity: O(degree) — walks the adjacency list.
 * Returns: number of neighbors written.
 * --------------------------------------------------------------------------- */
EXPORT int graph_get_neighbors(Graph* g, int movie_id, int* neighbors, int max_n) {
    if (!g || !neighbors || max_n <= 0) return 0;

    int slot = find_slot(g, movie_id);
    if (slot < 0) return 0;

    int count = 0;
    for (AdjNode* adj = g->nodes[slot].head; adj != NULL && count < max_n; adj = adj->next) {
        neighbors[count++] = adj->movie_id;
    }

    return count;
}
