/*
 * test_all.c — Unit tests for all CineMood C data structures
 *
 * Tests: Hash Table, Trie, Max-Heap, Graph (BFS)
 * Prints PASS/FAIL for each test with timing information.
 *
 * Compile: gcc -O2 -Wall -o test_structs tests/test_all.c hashtable.c trie.c heap.c graph.c
 * Run:     ./test_structs
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <assert.h>

#include "common.h"
#include "hashtable.h"
#include "trie.h"
#include "heap.h"
#include "graph.h"

/* Simple test framework */
static int tests_passed = 0;
static int tests_failed = 0;

#define TEST(name) printf("\n  [TEST] %s ... ", name)
#define PASS() do { printf("PASS"); tests_passed++; } while(0)
#define FAIL(msg) do { printf("FAIL: %s", msg); tests_failed++; } while(0)
#define ASSERT_TRUE(cond, msg) do { if (!(cond)) { FAIL(msg); return; } } while(0)
#define ASSERT_EQ_INT(a, b, msg) ASSERT_TRUE((a) == (b), msg)
#define ASSERT_EQ_DBL(a, b, msg) ASSERT_TRUE(((a) - (b)) < 0.01 && ((b) - (a)) < 0.01, msg)

/* Get time in milliseconds */
static double get_time_ms(void) {
    return (double)clock() / CLOCKS_PER_SEC * 1000.0;
}

/* =========================================================================
 * HASH TABLE TESTS
 * ========================================================================= */
static void test_ht_create(void) {
    TEST("Hash table creation");
    HashTable *ht = ht_create(128);
    ASSERT_TRUE(ht != NULL, "ht_create returned NULL");
    ASSERT_EQ_INT(ht_size(ht), 0, "new table should be empty");
    ht_destroy(ht);
    PASS();
}

static void test_ht_insert_and_search(void) {
    TEST("Hash table insert & search movies");
    HashTable *ht = ht_create(64);

    ht_insert_movie(ht, 550, "Fight Club", 8.4, 1999, "Drama,Thriller");
    ht_insert_movie(ht, 680, "Pulp Fiction", 8.9, 1994, "Crime,Drama");
    ht_insert_movie(ht, 155, "The Dark Knight", 9.0, 2008, "Action,Crime,Drama");

    ASSERT_EQ_INT(ht_size(ht), 3, "should have 3 entries");

    MovieEntry result;
    int found = ht_search_by_id(ht, 550, &result);
    ASSERT_TRUE(found == 1, "Fight Club should be found");
    ASSERT_TRUE(strcmp(result.title, "Fight Club") == 0, "title mismatch");
    ASSERT_EQ_DBL(result.rating, 8.4, "rating mismatch");
    ASSERT_EQ_INT(result.year, 1999, "year mismatch");

    found = ht_search_by_id(ht, 99999, &result);
    ASSERT_TRUE(found == 0, "non-existent should not be found");

    ht_destroy(ht);
    PASS();
}

static void test_ht_insert_100(void) {
    TEST("Hash table insert 100 movies & search all");
    double start = get_time_ms();
    HashTable *ht = ht_create(64); /* small capacity to force collisions */
    char title[64];

    for (int i = 0; i < 100; i++) {
        snprintf(title, sizeof(title), "Movie %d", i);
        ht_insert_movie(ht, i + 1000, title, 5.0 + (i % 50) * 0.1, 2000 + (i % 24), "Drama");
    }
    double insert_time = get_time_ms() - start;

    ASSERT_EQ_INT(ht_size(ht), 100, "should have 100 entries");

    start = get_time_ms();
    MovieEntry result;
    for (int i = 0; i < 100; i++) {
        int found = ht_search_by_id(ht, i + 1000, &result);
        ASSERT_TRUE(found == 1, "all 100 should be found");
    }
    double search_time = get_time_ms() - start;

    int num_entries, num_buckets, max_chain;
    double load_factor;
    ht_get_stats(ht, &num_entries, &num_buckets, &max_chain, &load_factor);

    printf("PASS (insert: %.3fms, search: %.3fms, load: %.2f, max_chain: %d)",
           insert_time, search_time, load_factor, max_chain);
    tests_passed++;

    ht_destroy(ht);
}

static void test_ht_person(void) {
    TEST("Hash table person insert & search");
    HashTable *ht = ht_create(32);

    ht_insert_person(ht, 525, "Christopher Nolan", 8.2, 12);
    ht_insert_person(ht, 138, "Quentin Tarantino", 8.0, 10);

    PersonEntry person;
    int found = ht_search_person_by_id(ht, 525, &person);
    ASSERT_TRUE(found == 1, "Nolan should be found");
    ASSERT_TRUE(strcmp(person.name, "Christopher Nolan") == 0, "name mismatch");
    ASSERT_EQ_INT(person.movie_count, 12, "movie_count mismatch");

    ht_destroy(ht);
    PASS();
}

/* =========================================================================
 * TRIE TESTS
 * ========================================================================= */
static void test_trie_create(void) {
    TEST("Trie creation");
    Trie *t = trie_create();
    ASSERT_TRUE(t != NULL, "trie_create returned NULL");
    ASSERT_EQ_INT(trie_node_count(t), 1, "new trie should have 1 node (root)");
    trie_destroy(t);
    PASS();
}

static void test_trie_insert_and_autocomplete(void) {
    TEST("Trie insert & autocomplete");
    Trie *t = trie_create();

    trie_insert(t, "The Dark Knight", 155, "movie", 9.0);
    trie_insert(t, "The Dark Knight Rises", 49026, "movie", 8.4);
    trie_insert(t, "The Departed", 1422, "movie", 8.5);
    trie_insert(t, "The Godfather", 238, "movie", 9.2);
    trie_insert(t, "Thor", 10195, "movie", 7.0);
    trie_insert(t, "Titanic", 597, "movie", 7.9);

    SearchResult results[10];
    int count = trie_autocomplete(t, "the d", results, 10);
    ASSERT_TRUE(count >= 3, "should find at least 3 'the d' matches");

    /* Verify results are sorted by score descending */
    for (int i = 0; i < count - 1; i++) {
        ASSERT_TRUE(results[i].score >= results[i+1].score, "results should be sorted by score");
    }

    count = trie_autocomplete(t, "th", results, 10);
    ASSERT_TRUE(count >= 5, "should find at least 5 'th' matches");

    count = trie_autocomplete(t, "xyz", results, 10);
    ASSERT_EQ_INT(count, 0, "'xyz' should have 0 matches");

    trie_destroy(t);
    PASS();
}

static void test_trie_case_insensitive(void) {
    TEST("Trie case-insensitive search");
    Trie *t = trie_create();

    trie_insert(t, "Inception", 27205, "movie", 8.4);
    trie_insert(t, "Interstellar", 157336, "movie", 8.6);

    SearchResult results[10];
    int count1 = trie_autocomplete(t, "in", results, 10);
    int count2 = trie_autocomplete(t, "IN", results, 10);
    int count3 = trie_autocomplete(t, "In", results, 10);

    ASSERT_TRUE(count1 == count2 && count2 == count3, "case should not matter");
    ASSERT_TRUE(count1 >= 2, "should find at least 2 matches");

    trie_destroy(t);
    PASS();
}

static void test_trie_search_count(void) {
    TEST("Trie search count");
    Trie *t = trie_create();

    trie_insert(t, "Batman Begins", 272, "movie", 7.7);
    trie_insert(t, "Batman Returns", 364, "movie", 7.0);
    trie_insert(t, "Batman v Superman", 209112, "movie", 6.3);
    trie_insert(t, "Batwoman", 89247, "movie", 5.5);

    int count = trie_search_count(t, "bat");
    ASSERT_TRUE(count >= 4, "should find at least 4 'bat' matches");

    count = trie_search_count(t, "batman");
    ASSERT_TRUE(count >= 3, "should find at least 3 'batman' matches");

    trie_destroy(t);
    PASS();
}

/* =========================================================================
 * HEAP TESTS
 * ========================================================================= */
static void test_heap_create(void) {
    TEST("Heap creation");
    Heap *h = heap_create(100);
    ASSERT_TRUE(h != NULL, "heap_create returned NULL");
    ASSERT_EQ_INT(heap_size(h), 0, "new heap should be empty");
    heap_destroy(h);
    PASS();
}

static void test_heap_insert_and_extract(void) {
    TEST("Heap insert & extract max");
    Heap *h = heap_create(100);

    heap_insert(h, 1, "Movie A", 7.5, 2020, "");
    heap_insert(h, 2, "Movie B", 9.0, 2019, "");
    heap_insert(h, 3, "Movie C", 8.2, 2021, "");
    heap_insert(h, 4, "Movie D", 6.0, 2018, "");
    heap_insert(h, 5, "Movie E", 8.8, 2022, "");

    ASSERT_EQ_INT(heap_size(h), 5, "should have 5 items");

    /* Peek should return highest */
    int id; char title[512]; double score;
    heap_peek(h, &id, title, &score);
    ASSERT_EQ_INT(id, 2, "peek should return Movie B (9.0)");
    ASSERT_EQ_DBL(score, 9.0, "peek score should be 9.0");

    /* Extract should return in descending order */
    double prev_score = 100.0;
    int year; char extra[512];
    while (heap_size(h) > 0) {
        heap_extract_max(h, &id, title, &score, &year, extra);
        ASSERT_TRUE(score <= prev_score, "should extract in descending order");
        prev_score = score;
    }

    ASSERT_EQ_INT(heap_size(h), 0, "heap should be empty after extracting all");

    heap_destroy(h);
    PASS();
}

static void test_heap_extract_top_n(void) {
    TEST("Heap extract top N");
    Heap *h = heap_create(100);

    heap_insert(h, 1, "Low", 3.0, 2020, "");
    heap_insert(h, 2, "Mid", 6.5, 2019, "");
    heap_insert(h, 3, "High", 9.5, 2021, "");
    heap_insert(h, 4, "Mid2", 7.0, 2018, "");
    heap_insert(h, 5, "Top", 9.8, 2022, "");

    int ids[3]; char titles[3][512]; double scores[3]; int years[3];
    int count = heap_extract_top_n(h, 3, ids, titles, scores, years);

    ASSERT_EQ_INT(count, 3, "should extract 3");
    ASSERT_EQ_DBL(scores[0], 9.8, "first should be 9.8");
    ASSERT_EQ_DBL(scores[1], 9.5, "second should be 9.5");
    ASSERT_EQ_DBL(scores[2], 7.0, "third should be 7.0");

    heap_destroy(h);
    PASS();
}

/* =========================================================================
 * GRAPH TESTS
 * ========================================================================= */
static void test_graph_create(void) {
    TEST("Graph creation");
    Graph *g = graph_create(100);
    ASSERT_TRUE(g != NULL, "graph_create returned NULL");
    ASSERT_EQ_INT(graph_node_count(g), 0, "new graph should have 0 nodes");
    ASSERT_EQ_INT(graph_edge_count(g), 0, "new graph should have 0 edges");
    graph_destroy(g);
    PASS();
}

static void test_graph_add_edges(void) {
    TEST("Graph add edges & neighbor query");
    Graph *g = graph_create(100);

    /* Movie 1 shares actors with Movie 2 and 3 */
    graph_add_edge(g, 1, 2, 1);
    graph_add_edge(g, 1, 3, 1);
    /* Movie 2 shares director with Movie 4 */
    graph_add_edge(g, 2, 4, 1);
    /* Movie 3 shares genre with Movie 5 */
    graph_add_edge(g, 3, 5, 1);

    ASSERT_TRUE(graph_edge_count(g) >= 4, "should have at least 4 edges");

    int neighbors[10];
    int count = graph_get_neighbors(g, 1, neighbors, 10);
    ASSERT_TRUE(count >= 2, "movie 1 should have at least 2 neighbors");

    graph_destroy(g);
    PASS();
}

static void test_graph_bfs(void) {
    TEST("Graph BFS similar movies");
    Graph *g = graph_create(100);

    /* Build a small graph:
     * 1 -- 2 -- 4
     * |         |
     * 3 -- 5    6
     */
    graph_add_edge(g, 1, 2, 1);
    graph_add_edge(g, 1, 3, 1);
    graph_add_edge(g, 2, 4, 1);
    graph_add_edge(g, 3, 5, 1);
    graph_add_edge(g, 4, 6, 1);

    SimilarResult results[10];
    int count = graph_bfs_similar(g, 1, results, 10);

    ASSERT_TRUE(count >= 4, "BFS from 1 should find at least 4 other movies");

    /* Distance 1 neighbors: 2 and 3 */
    int found_dist1 = 0;
    int found_dist2 = 0;
    for (int i = 0; i < count; i++) {
        if (results[i].distance == 1) found_dist1++;
        if (results[i].distance == 2) found_dist2++;
    }
    ASSERT_TRUE(found_dist1 >= 2, "should have at least 2 distance-1 neighbors");
    ASSERT_TRUE(found_dist2 >= 2, "should have at least 2 distance-2 neighbors");

    graph_destroy(g);
    PASS();
}

/* =========================================================================
 * MAIN
 * ========================================================================= */
int main(void) {
    printf("============================================\n");
    printf(" CineMood C Data Structures — Unit Tests\n");
    printf("============================================\n");

    double start = get_time_ms();

    printf("\n--- Hash Table ---");
    test_ht_create();
    test_ht_insert_and_search();
    test_ht_insert_100();
    test_ht_person();

    printf("\n\n--- Trie ---");
    test_trie_create();
    test_trie_insert_and_autocomplete();
    test_trie_case_insensitive();
    test_trie_search_count();

    printf("\n\n--- Max-Heap ---");
    test_heap_create();
    test_heap_insert_and_extract();
    test_heap_extract_top_n();

    printf("\n\n--- Graph (BFS) ---");
    test_graph_create();
    test_graph_add_edges();
    test_graph_bfs();

    double total_time = get_time_ms() - start;

    printf("\n\n============================================\n");
    printf(" Results: %d passed, %d failed (%.1fms)\n", tests_passed, tests_failed, total_time);
    printf("============================================\n");

    return tests_failed > 0 ? 1 : 0;
}
