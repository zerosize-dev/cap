#include "simdjson.h"
#include <cstdint>
using namespace simdjson;
struct rs { const void *ptr; size_t byte_len; }; struct rsm { void *ptr; size_t byte_len; };
struct rr { int32_t status; uint32_t reserved; uint64_t bits; };
static dom::parser *P;
extern "C" rr fl(const rs *src, rsm *, rsm *, int64_t L){
  if(!P){ get_active_implementation()=get_available_implementations()["icelake"]; P=new dom::parser(); P->allocate(L+64); }
  dom::element e; auto err=P->parse((const uint8_t*)src->ptr,(size_t)L,false).get(e);
  return rr{err?1:0,0,(uint64_t)L};
}
