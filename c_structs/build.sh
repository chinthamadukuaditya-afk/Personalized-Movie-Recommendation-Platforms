#!/bin/bash
set -e

echo "============================================"
echo " CineMood - Building C Data Structures"
echo "============================================"
echo ""

# Check for gcc
if ! command -v gcc &> /dev/null; then
    echo "[ERROR] GCC not found!"
    echo ""
    echo "Install GCC:"
    echo "  Ubuntu/Debian: sudo apt-get install gcc"
    echo "  Fedora:        sudo dnf install gcc"
    echo "  macOS:         xcode-select --install"
    exit 1
fi

echo "[1/2] Compiling shared library..."
if [[ "$OSTYPE" == "darwin"* ]]; then
    gcc -shared -O2 -Wall -Wextra -fPIC -o cinemood.dylib hashtable.c trie.c heap.c graph.c
    echo "[OK] Created cinemood.dylib"
else
    gcc -shared -O2 -Wall -Wextra -fPIC -o cinemood.so hashtable.c trie.c heap.c graph.c
    echo "[OK] Created cinemood.so"
fi

echo ""
echo "[2/2] Compiling unit tests..."
gcc -O2 -Wall -Wextra -I. -o test_structs tests/test_all.c hashtable.c trie.c heap.c graph.c

echo "[OK] Created test_structs"
echo ""
echo "Running tests..."
./test_structs

echo ""
echo "============================================"
echo " Build complete!"
echo "============================================"
