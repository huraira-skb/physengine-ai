CC ?= gcc
CFLAGS ?= -O2 -std=c17 -Wall -Wextra -Wpedantic
LDLIBS ?= -lm
.PHONY: all test clean benchmark
all: physengine
physengine: main.c physengine.c physengine.h
	$(CC) $(CFLAGS) main.c physengine.c -o $@ $(LDLIBS)
test_engine: test_engine.c physengine.c physengine.h
	$(CC) $(CFLAGS) test_engine.c physengine.c -o $@ $(LDLIBS)
test: test_engine physengine
	./test_engine
	python -m unittest -v test_api.py
benchmark: physengine
	python benchmark.py
clean:
	$(RM) physengine physengine.exe test_engine
