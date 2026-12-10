// Times simdjson DOM parse per implementation kernel (icelake/haswell/westmere/fallback)
// usage: sj_impl_bench file.json [seconds]
#include "simdjson.h"
#include <chrono>
#include <cstdio>
#include <algorithm>
#include <vector>
using namespace simdjson;
int main(int argc, char **argv) {
  if (argc < 2) return 1;
  double secs = argc > 2 ? atof(argv[2]) : 0.5;
  padded_string json;
  if (padded_string::load(argv[1]).get(json)) { fprintf(stderr, "load fail\n"); return 1; }
  for (auto &impl : get_available_implementations()) {
    if (!impl->supported_by_runtime_system()) continue;
    get_active_implementation() = impl;
    dom::parser parser;
    dom::element doc;
    if (parser.parse(json).get(doc)) { printf("%-9s parse error\n", impl->name().c_str()); continue; }
    std::vector<double> t;
    auto start = std::chrono::steady_clock::now();
    while (std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count() < secs) {
      auto a = std::chrono::steady_clock::now();
      parser.parse(json).get(doc);
      auto b = std::chrono::steady_clock::now();
      t.push_back(std::chrono::duration<double>(b - a).count());
    }
    std::sort(t.begin(), t.end());
    double med = t[t.size() / 2];
    printf("%-9s %7.3f GB/s (median of %zu)  best %7.3f\n", impl->name().c_str(), json.size() / med / 1e9, t.size(), json.size() / t[0] / 1e9);
  }
}
