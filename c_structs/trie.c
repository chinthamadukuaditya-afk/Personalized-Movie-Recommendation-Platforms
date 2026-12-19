/*
 * trie.c — Trie implementation for CineMood autocomplete
 *
 * Case-insensitive prefix tree supporting a-z, 0-9, space, and common
 * punctuation characters.  Autocomplete performs DFS from the prefix node
 * and maintains a sorted result buffer (insertion sort by score descending).
 */

#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "trie.h"

/* ---------------------------------------------------------------------------
 * char_to_index — map a character to its trie child index [0..48].
 *
 * Mapping layout:
 *   0–25  : a–z  (letters, case-insensitive)
 *   26–35 : 0–9  (digits)
 *   36    : space
 *   37–48 : . , ' - : ; ! ? & / ( )   (punctuation)
 *
 * Returns -1 for unsupported characters (they are skipped).
 * Time complexity: O(1).
 * --------------------------------------------------------------------------- */
static int char_to_index(char c) {
    c = (char)tolower((unsigned char)c);

    if (c >= 'a' && c <= 'z') return c - 'a';          /* 0–25  */
    if (c >= '0' && c <= '9') return 26 + (c - '0');    /* 26–35 */
    if (c == ' ')  return 36;
    if (c == '.')  return 37;
    if (c == ',')  return 38;
    if (c == '\'') return 39;
    if (c == '-')  return 40;
    if (c == ':')  return 41;
    if (c == ';')  return 42;
    if (c == '!')  return 43;
    if (c == '?')  return 44;
    if (c == '&')  return 45;
    if (c == '/')  return 46;
    if (c == '(')  return 47;
    if (c == ')')  return 48;

    return -1;  /* unsupported character — skip it */
}

/* ---------------------------------------------------------------------------
 * create_node — allocate and zero-initialize a new TrieNode.
 *
 * Time complexity: O(1) (calloc of fixed-size struct).
 * --------------------------------------------------------------------------- */
static TrieNode* create_node(void) {
    TrieNode* node = (TrieNode*)calloc(1, sizeof(TrieNode));
    return node;
}

/* ---------------------------------------------------------------------------
 * trie_create — allocate a new Trie with an empty root node.
 *
 * Time complexity: O(1).
 * --------------------------------------------------------------------------- */
EXPORT Trie* trie_create(void) {
    Trie* t = (Trie*)malloc(sizeof(Trie));
    if (!t) return NULL;

    t->root = create_node();
    if (!t->root) {
        free(t);
        return NULL;
    }
    t->node_count = 1;  /* root counts as one node */
    return t;
}

/* ---------------------------------------------------------------------------
 * trie_insert — insert a word into the trie with associated metadata.
 *
 * Characters not in the supported alphabet are silently skipped.
 *
 * Time complexity: O(L) where L = strlen(word).
 * --------------------------------------------------------------------------- */
EXPORT void trie_insert(Trie* t, const char* word, int id,
                        const char* type, double score) {
    if (!t || !word) return;

    TrieNode* cur = t->root;

    for (int i = 0; word[i] != '\0'; i++) {
        int idx = char_to_index(word[i]);
        if (idx < 0) continue;  /* skip unsupported chars */

        if (!cur->children[idx]) {
            cur->children[idx] = create_node();
            if (!cur->children[idx]) return;  /* allocation failure */
            t->node_count++;
        }
        cur = cur->children[idx];
    }

    /* Mark this node as a terminal (end of word) */
    cur->is_terminal = 1;
    cur->id          = id;
    cur->score       = score;

    strncpy(cur->text, word, MAX_TITLE_LEN - 1);
    cur->text[MAX_TITLE_LEN - 1] = '\0';

    strncpy(cur->type, type ? type : "movie", MAX_ID_LEN - 1);
    cur->type[MAX_ID_LEN - 1] = '\0';
}

/* ---------------------------------------------------------------------------
 * sorted_insert — insert a SearchResult into a sorted array (descending by
 * score), maintaining at most max_results entries.
 *
 * Uses insertion sort logic: shift smaller-score entries right.
 * Time complexity: O(max_results) per call.
 *
 * Parameters:
 *   results      The sorted result array
 *   count        Pointer to current number of results in the array
 *   max_results  Maximum capacity of the array
 *   node         The terminal TrieNode to insert
 * --------------------------------------------------------------------------- */
static void sorted_insert(SearchResult* results, int* count,
                          int max_results, const TrieNode* node) {
    int n = *count;

    /* If array is full and this score is <= the smallest, skip */
    if (n >= max_results && node->score <= results[n - 1].score) {
        return;
    }

    /* Find insertion position (descending order by score) */
    int pos = n;  /* default: append at end */
    for (int i = 0; i < n; i++) {
        if (node->score > results[i].score) {
            pos = i;
            break;
        }
    }

    /* If array is full, we'll drop the last element */
    int shift_end = (n < max_results) ? n : n - 1;

    /* Shift elements right to make room */
    for (int i = shift_end; i > pos; i--) {
        results[i] = results[i - 1];
    }

    /* Insert the new result */
    strncpy(results[pos].text, node->text, MAX_TITLE_LEN - 1);
    results[pos].text[MAX_TITLE_LEN - 1] = '\0';
    results[pos].id    = node->id;
    strncpy(results[pos].type, node->type, MAX_ID_LEN - 1);
    results[pos].type[MAX_ID_LEN - 1] = '\0';
    results[pos].score = node->score;

    if (n < max_results) {
        *count = n + 1;
    }
}

/* ---------------------------------------------------------------------------
 * dfs_collect — depth-first traversal from `node`, collecting terminal nodes
 * into the sorted results array.
 *
 * Time complexity: O(S) where S = number of nodes in the subtree.
 * Each terminal found triggers an O(max_results) sorted_insert.
 * --------------------------------------------------------------------------- */
static void dfs_collect(const TrieNode* node, SearchResult* results,
                        int* count, int max_results) {
    if (!node) return;

    if (node->is_terminal) {
        sorted_insert(results, count, max_results, node);
    }

    /* Recurse into all children */
    for (int i = 0; i < TRIE_ALPHABET_SIZE; i++) {
        if (node->children[i]) {
            dfs_collect(node->children[i], results, count, max_results);
        }
    }
}

/* ---------------------------------------------------------------------------
 * trie_autocomplete — find up to max_results completions for `prefix`,
 * returned in descending order of score.
 *
 * Algorithm:
 *   1. Walk the trie following `prefix` characters — O(P).
 *   2. DFS from the prefix node collecting terminals — O(K subtree nodes).
 *   3. Maintain sorted buffer via insertion sort — O(K * max_results).
 *
 * Overall: O(P + K * max_results) ≈ O(P + K) when max_results is small.
 *
 * Returns: number of results written into `results`.
 * --------------------------------------------------------------------------- */
EXPORT int trie_autocomplete(Trie* t, const char* prefix,
                             SearchResult* results, int max_results) {
    if (!t || !prefix || !results || max_results <= 0) return 0;

    /* Navigate to the prefix node — O(P) */
    TrieNode* cur = t->root;
    for (int i = 0; prefix[i] != '\0'; i++) {
        int idx = char_to_index(prefix[i]);
        if (idx < 0) continue;  /* skip unsupported chars */

        if (!cur->children[idx]) {
            return 0;  /* prefix not in trie */
        }
        cur = cur->children[idx];
    }

    /* DFS from prefix node, collecting and sorting results — O(K) */
    int count = 0;
    dfs_collect(cur, results, &count, max_results);
    return count;
}

/* ---------------------------------------------------------------------------
 * destroy_node — recursively free a TrieNode and all its descendants.
 *
 * Time complexity: O(N) where N = number of nodes in subtree.
 * --------------------------------------------------------------------------- */
static void destroy_node(TrieNode* node) {
    if (!node) return;

    for (int i = 0; i < TRIE_ALPHABET_SIZE; i++) {
        if (node->children[i]) {
            destroy_node(node->children[i]);
        }
    }
    free(node);
}

/* ---------------------------------------------------------------------------
 * trie_destroy — free the entire trie.
 *
 * Time complexity: O(N) where N = total nodes.
 * --------------------------------------------------------------------------- */
EXPORT void trie_destroy(Trie* t) {
    if (!t) return;
    destroy_node(t->root);
    free(t);
}

/* ---------------------------------------------------------------------------
 * trie_node_count — return total number of nodes allocated.
 *
 * Time complexity: O(1).
 * --------------------------------------------------------------------------- */
EXPORT int trie_node_count(Trie* t) {
    if (!t) return 0;
    return t->node_count;
}

/* ---------------------------------------------------------------------------
 * count_terminals — recursively count terminal nodes under `node`.
 *
 * Time complexity: O(S) where S = subtree size.
 * --------------------------------------------------------------------------- */
static int count_terminals(const TrieNode* node) {
    if (!node) return 0;

    int count = node->is_terminal ? 1 : 0;

    for (int i = 0; i < TRIE_ALPHABET_SIZE; i++) {
        if (node->children[i]) {
            count += count_terminals(node->children[i]);
        }
    }
    return count;
}

/* ---------------------------------------------------------------------------
 * trie_search_count — count how many entries match the given prefix.
 *
 * Walks to the prefix node in O(P), then counts terminals in O(S).
 * Overall: O(P + S) where P = prefix length, S = subtree node count.
 * --------------------------------------------------------------------------- */
EXPORT int trie_search_count(Trie* t, const char* prefix) {
    if (!t || !prefix) return 0;

    /* Navigate to prefix node — O(P) */
    TrieNode* cur = t->root;
    for (int i = 0; prefix[i] != '\0'; i++) {
        int idx = char_to_index(prefix[i]);
        if (idx < 0) continue;

        if (!cur->children[idx]) {
            return 0;
        }
        cur = cur->children[idx];
    }

    /* Count terminals in subtree — O(S) */
    return count_terminals(cur);
}
