CXXFLAGS = -std=gnu++17 -O1 -g -Wall -Wextra -Wno-unused-parameter -fsanitize=address,undefined -fno-sanitize-recover=undefined
CORE = $(wildcard ../lib/luno/*.cpp)
HEADERS = $(wildcard ../lib/luno/*.h) pc.h
all: test
	./test ../../../server $(wildcard essai.mp3)
test sim: %: %.cpp $(CORE) $(HEADERS)
	$(CXX) $(CXXFLAGS) -o $@ $< $(CORE) -pthread
.PHONY: all
