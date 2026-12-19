CC = gcc
CFLAGS = -O2 -Wall -Wextra -fPIC -I.
SOURCES = hashtable.c trie.c heap.c graph.c
TEST_SOURCES = tests/test_all.c $(SOURCES)

ifeq ($(OS),Windows_NT)
    TARGET = cinemood.dll
    LDFLAGS = -shared -Wl,--out-implib,cinemood.lib
    TEST_TARGET = test_structs.exe
    RM = del /f
else
    UNAME_S := $(shell uname -s)
    ifeq ($(UNAME_S),Darwin)
        TARGET = cinemood.dylib
    else
        TARGET = cinemood.so
    endif
    LDFLAGS = -shared
    TEST_TARGET = test_structs
    RM = rm -f
endif

.PHONY: all clean test

all: $(TARGET)

$(TARGET): $(SOURCES) common.h hashtable.h trie.h heap.h graph.h
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $(SOURCES)

test: $(TEST_TARGET)
	./$(TEST_TARGET)

$(TEST_TARGET): $(TEST_SOURCES)
	$(CC) $(CFLAGS) -o $@ $(TEST_SOURCES)

clean:
	$(RM) cinemood.dll cinemood.so cinemood.dylib cinemood.lib $(TEST_TARGET)
