#!/bin/sh
# Fetches pinned simdjson and yyjson releases into deps/ and builds the baseline with -O3 -march=native.
set -e
cd "$(dirname "$0")"
CXX=${CXX:-g++}
CC=${CC:-gcc}
fetch() { [ -d "deps/$1" ] || git clone -q --depth 1 --branch "$3" -c advice.detachedHead=false "https://github.com/$2.git" "deps/$1"; }
mkdir -p deps
fetch simdjson simdjson/simdjson v5.5.0
fetch yyjson ibireme/yyjson 0.13.0
$CC -O3 -march=native -DNDEBUG -c deps/yyjson/src/yyjson.c -o deps/yyjson.o
$CXX -O3 -march=native -DNDEBUG -std=c++20 -Ideps/simdjson/singleheader -Ideps/yyjson/src \
  main.cpp deps/simdjson/singleheader/simdjson.cpp deps/yyjson.o -o cbaseline
