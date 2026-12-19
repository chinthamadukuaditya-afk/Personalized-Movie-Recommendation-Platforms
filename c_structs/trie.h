/*
 * trie.h — Trie (prefix tree) for autocomplete in CineMood
 *
 * Supports case-insensitive prefix search over movie titles and person names.
 * Each leaf/terminal node stores a SearchResult (id, type, score) so the
 * autocomplete can return ranked results.
 */

#ifndef CINEMOOD_TRIE_H
#define CINEMOOD_TRIE_H

#include "common.h"

/* ---------------------------------------------------------------------------
 * Character mapping:
 *   We support a-z (26), 0-9 (10), space (1), and punctuation:
 *   . , ' - : ; ! ? & / ( )   — 12 chars
 *   Total alphabet size = 26 + 10 + 1 + 12 = 49
 * --------------------------------------------------------------------------- */
#define TRIE_ALPHABET_SIZE 49

/* ---------------------------------------------------------------------------
 * TrieNode — a single node in the trie.
 *
 * children[]   Pointers to child nodes (NULL if absent)
 * is_terminal  1 if this node marks the end of an inserted string
 * id           Associated record ID (valid when is_terminal == 1)
 * type         "movie" or "person"
 * score        Relevance score for ranking autocomplete results
 * text         The full original text that was inserted
 * --------------------------------------------------------------------------- */
typedef struct TrieNode {
    struct TrieNode* children[TRIE_ALPHABET_SIZE];
    int    is_terminal;
    int    id;
    char   type[MAX_ID_LEN];
    double score;
    char   text[MAX_TITLE_LEN];
} TrieNode;

/* ---------------------------------------------------------------------------
 * Trie — top-level trie container.
 *
 * root        Pointer to the root node (never NULL after trie_create)
 * node_count  Total number of TrieNode structs allocated
 * --------------------------------------------------------------------------- */
typedef struct {
    TrieNode* root;
    int       node_count;
} Trie;

/* ---------------------------------------------------------------------------
 * Public API
 * --------------------------------------------------------------------------- */

/* Create a new empty trie. O(1). */
EXPORT Trie* trie_create(void);

/* Insert a word with associated metadata. O(L) where L = strlen(word). */
EXPORT void trie_insert(Trie* t, const char* word, int id,
                        const char* type, double score);

/* Autocomplete: find up to max_results entries matching prefix, sorted by
 * score descending.  O(P + K) where P = prefix length, K = results gathered. */
EXPORT int trie_autocomplete(Trie* t, const char* prefix,
                             SearchResult* results, int max_results);

/* Free the entire trie. O(N) where N = node_count. */
EXPORT void trie_destroy(Trie* t);

/* Return total number of trie nodes allocated. O(1). */
EXPORT int trie_node_count(Trie* t);

/* Return number of terminal nodes reachable from prefix. O(P + subtree). */
EXPORT int trie_search_count(Trie* t, const char* prefix);

#endif /* CINEMOOD_TRIE_H */
