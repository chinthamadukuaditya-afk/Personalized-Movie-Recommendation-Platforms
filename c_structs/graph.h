/*
 * graph.h — Graph with adjacency lists and BFS for CineMood
 *
 * Represents movie similarity as a weighted undirected graph.
 * BFS finds movies similar to a source, ordered by distance.
 */

#ifndef CINEMOOD_GRAPH_H
#define CINEMOOD_GRAPH_H

#include "common.h"

/* ---------------------------------------------------------------------------
 * AdjNode — a single neighbor in an adjacency list.
 *
 * Fields:
 *   movie_id   ID of the neighboring movie
 *   weight     Edge weight (e.g., number of shared genres)
 *   next       Pointer to next neighbor in the linked list
 * --------------------------------------------------------------------------- */
typedef struct AdjNode {
    int             movie_id;
    int             weight;
    struct AdjNode* next;
} AdjNode;

/* ---------------------------------------------------------------------------
 * GraphNode — a node in the graph, representing a movie.
 *
 * Fields:
 *   movie_id   The movie's ID
 *   head       Head of the adjacency list (linked list of AdjNode)
 *   in_use     1 if this slot is occupied, 0 otherwise
 * --------------------------------------------------------------------------- */
typedef struct {
    int      movie_id;
    AdjNode* head;
    int      in_use;
} GraphNode;

/* ---------------------------------------------------------------------------
 * Graph — the top-level graph container.
 *
 * Uses a hash-map style approach: movie_id is mapped to an internal index
 * via a simple hash-and-probe scheme so we don't need movie IDs to be
 * contiguous.
 *
 * Fields:
 *   nodes       Array of GraphNode slots
 *   max_nodes   Capacity (number of slots)
 *   node_count  Number of distinct movie nodes added
 *   edge_count  Total number of directed edges (each undirected edge = 2)
 * --------------------------------------------------------------------------- */
typedef struct {
    GraphNode* nodes;
    int        max_nodes;
    int        node_count;
    int        edge_count;
} Graph;

/* ---------------------------------------------------------------------------
 * Public API
 * --------------------------------------------------------------------------- */

/* Create a graph that can hold up to max_nodes distinct movie nodes. O(max_nodes). */
EXPORT Graph* graph_create(int max_nodes);

/* Add an undirected edge between movie_id1 and movie_id2 with given weight.
 * O(1) amortized (hash lookup + list prepend). */
EXPORT void graph_add_edge(Graph* g, int movie_id1, int movie_id2, int weight);

/* BFS from source_id, returning up to max_results similar movies sorted by
 * distance. O(V + E) for BFS traversal. */
EXPORT int graph_bfs_similar(Graph* g, int source_id,
                             SimilarResult* results, int max_results);

/* Return number of distinct movie nodes. O(1). */
EXPORT int graph_node_count(Graph* g);

/* Return total number of directed edges. O(1). */
EXPORT int graph_edge_count(Graph* g);

/* Free the graph and all adjacency lists. O(V + E). */
EXPORT void graph_destroy(Graph* g);

/* Get IDs of direct neighbors of a movie. O(degree). */
EXPORT int graph_get_neighbors(Graph* g, int movie_id, int* neighbors, int max_n);

#endif /* CINEMOOD_GRAPH_H */
