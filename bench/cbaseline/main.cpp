// Baseline: simdjson (DOM, On-Demand) and yyjson throughput, the same measurement as simdjson-baseline.
// Usage: cbaseline <simdjson-dom|simdjson-dom-many|simdjson-ondemand|yyjson|yyjson-insitu> <file> [--ndjson] [--iters N]
// - simdjson-dom: dom::parser, reused; builds simdjson's tape (the counterpart of a full tape parse).
// - simdjson-dom-many: NDJSON only, simdjson's batched parse_many (iterating every document).
// - simdjson-ondemand: On-Demand with a full traversal that reads every value, since a full parse must.
// - yyjson: yyjson_read_opts with a reused dynamic allocator; it does not modify its input.
// - yyjson-insitu: whole files only; the input is copied before each iteration, outside the timed region.
// Prints one JSON line: median GB/s and TSC cycles per byte.
#include "simdjson.h"
#include "yyjson.h"
#include <x86intrin.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>

using namespace simdjson;

static uint64_t walk(ondemand::value v) {
  ondemand::json_type t;
  if (v.type().get(t)) std::abort();
  switch (t) {
    case ondemand::json_type::array: {
      uint64_t s = 1;
      ondemand::array a; if (v.get_array().get(a)) std::abort();
      for (auto e : a) { ondemand::value x; if (e.get(x)) std::abort(); s += walk(x); }
      return s;
    }
    case ondemand::json_type::object: {
      uint64_t s = 1;
      ondemand::object o; if (v.get_object().get(o)) std::abort();
      for (auto f : o) {
        std::string_view k; if (f.unescaped_key().get(k)) std::abort();
        ondemand::value x; if (f.value().get(x)) std::abort();
        s += k.size() + walk(x);
      }
      return s;
    }
    case ondemand::json_type::number: {
      ondemand::number n; if (v.get_number().get(n)) std::abort();
      return n.is_double() ? (uint64_t)(n.get_double() != 0) : 1;
    }
    case ondemand::json_type::string: { std::string_view s; if (v.get_string().get(s)) std::abort(); return s.size(); }
    case ondemand::json_type::boolean: { bool b; if (v.get_bool().get(b)) std::abort(); return b; }
    default: { bool n; if (v.is_null().get(n)) std::abort(); return n; }
  }
}

static uint64_t walk_doc(ondemand::document &d) {
  // A scalar at the top level is not a value in On-Demand; these inputs are all objects or arrays.
  ondemand::value v; if (d.get_value().get(v)) std::abort();
  return walk(v);
}

int main(int argc, char **argv) {
  std::string mode = argv[1], path = argv[2];
  bool ndjson = false; size_t iters = 0;
  for (int i = 3; i < argc; i++) {
    if (!strcmp(argv[i], "--ndjson")) ndjson = true;
    if (!strcmp(argv[i], "--iters")) iters = strtoull(argv[i + 1], nullptr, 10);
  }
  std::ifstream f(path, std::ios::binary);
  std::string input((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
  size_t len = input.size();
  if (!iters) iters = std::clamp<size_t>(2000000000 / len, 5, 2000);
  std::vector<std::pair<size_t, size_t>> lines;
  if (ndjson) {
    size_t s = 0;
    for (size_t i = 0; i < len; i++) if (input[i] == '\n') { if (i > s) lines.push_back({s, i}); s = i + 1; }
    if (s < len) lines.push_back({s, len});
  } else lines.push_back({0, len});
  size_t maxline = 0; for (auto [a, b] : lines) maxline = std::max(maxline, b - a);
  // Padding for both libraries: zeros after the input. In NDJSON mode each line is parsed in place and
  // the following bytes serve as its padding (neither library writes to them in these modes).
  size_t pad = SIMDJSON_PADDING + YYJSON_PADDING_SIZE;
  std::vector<char> work(len + pad, 0);
  memcpy(work.data(), input.data(), len);
  dom::parser dp; if (dp.allocate(std::max<size_t>(maxline, 1 << 20))) std::abort();
  ondemand::parser op(std::max<size_t>(maxline, 1 << 20));
  yyjson_alc *alc = yyjson_alc_dyn_new();
  std::vector<double> times; std::vector<uint64_t> tscs; uint64_t checksum = 0;
  for (size_t it = 0; it < iters + 2; it++) {
    if (mode == "yyjson-insitu") memcpy(work.data(), input.data(), len);
    auto t0 = std::chrono::steady_clock::now(); uint64_t c0 = __rdtsc();
    if (mode == "simdjson-dom-many") {
      dom::document_stream ds; if (dp.parse_many((const uint8_t *)work.data(), len, 1 << 20).get(ds)) std::abort();
      for (auto d : ds) { dom::element e; if (d.get(e)) std::abort(); checksum += e.is_object(); }
    } else {
      for (auto [a, b] : lines) {
        char *p = work.data() + a; size_t n = b - a;
        if (mode == "simdjson-stage1") {
          if (dp.implementation->stage1((const uint8_t *)p, n, simdjson::stage1_mode::regular)) std::abort();
          checksum += dp.implementation->n_structural_indexes;
        } else if (mode == "simdjson-dom") {
          dom::element e; if (dp.parse((const uint8_t *)p, n, false).get(e)) std::abort();
          checksum += e.is_object();
        } else if (mode == "simdjson-ondemand") {
          ondemand::document d;
          if (op.iterate(padded_string_view(p, n, n + SIMDJSON_PADDING)).get(d)) std::abort();
          checksum += walk_doc(d);
        } else if (mode == "yyjson" || mode == "yyjson-insitu") {
          yyjson_read_flag fl = mode == "yyjson-insitu" ? YYJSON_READ_INSITU : 0;
          yyjson_doc *d = yyjson_read_opts(p, n, fl, alc, nullptr);
          if (!d) std::abort();
          checksum += yyjson_doc_get_val_count(d);
          yyjson_doc_free(d);
        } else { fprintf(stderr, "mode\n"); return 2; }
      }
    }
    uint64_t c1 = __rdtsc();
    times.push_back(std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
    tscs.push_back(c1 - c0);
  }
  times.erase(times.begin(), times.begin() + 2); tscs.erase(tscs.begin(), tscs.begin() + 2);
  std::sort(times.begin(), times.end()); std::sort(tscs.begin(), tscs.end());
  double med = times[times.size() / 2];
  printf("{\"parser\":\"%s\",\"file\":\"%s\",\"bytes\":%zu,\"iters\":%zu,\"median_s\":%.6f,\"gbps\":%.3f,"
         "\"best_gbps\":%.3f,\"tsc_cycles_per_byte\":%.3f,\"checksum\":%llu}\n", mode.c_str(), path.c_str(), len, iters, med,
         len / med / 1e9, len / times[0] / 1e9, (double)tscs[tscs.size() / 2] / len, (unsigned long long)checksum);
}
