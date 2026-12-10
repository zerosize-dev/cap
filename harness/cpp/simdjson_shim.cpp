// Minimal C shim over simdjson's DOM parser (tape-based, like cap) for the Rust benchmark.
#include "simdjson.h"
#include <cstdint>

extern "C" {
void *sj_new(size_t capacity) {
  auto *p = new simdjson::dom::parser();
  if (p->allocate(capacity) != simdjson::SUCCESS) { delete p; return nullptr; }
  return p;
}
void sj_free(void *p) { delete static_cast<simdjson::dom::parser *>(p); }
// `buf` must have SIMDJSON_PADDING readable bytes after `len`. Returns 0 on success.
int sj_parse(void *p, const uint8_t *buf, size_t len) {
  auto *parser = static_cast<simdjson::dom::parser *>(p);
  simdjson::dom::element doc;
  return int(parser->parse(buf, len, false).get(doc));
}
const char *sj_impl() { return simdjson::get_active_implementation()->name().data(); }
}
