#include "simdjson.h"
#include <cstdint>
#include <memory>
using namespace simdjson;
struct rs { const void *ptr; size_t byte_len; }; struct rsm { void *ptr; size_t byte_len; };
struct rr { int32_t status; uint32_t reserved; uint64_t bits; };
static std::unique_ptr<internal::dom_parser_implementation> D;
extern "C" rr fl(const rs *src, rsm *, rsm *, int64_t L){
  if(!D){ auto impl=get_available_implementations()["icelake"]; impl->create_dom_parser_implementation(L+64, 1024, D); }
  auto err=D->stage1((const uint8_t*)src->ptr,(size_t)L,stage1_mode::regular);
  return rr{err?1:0,0,(uint64_t)D->n_structural_indexes};
}
