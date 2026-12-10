// fdbg par.so 'json' stop spos : run frag_dbg and dump tape/stack header
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t n; } rs;
typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f)(const rs*, rsm*, rsm*, int64_t, int64_t, int64_t);
static int HD=1100;
int main(int argc, char **argv) {
  if(getenv("HD")) HD=atoi(getenv("HD")); void *h = dlopen(argv[1], RTLD_NOW); f fn = dlsym(h, "frag_dbg");
  const char *j = argv[2]; long n = strlen(j); long stop = atol(argv[3]), spos = atol(argv[4]);
  uint64_t *s = calloc((n>>3)+4, 8); memcpy(s, j, n);
  uint64_t *st = calloc(2048, 8), *t = calloc(4096*2, 8);
  rs a = {s, ((n>>3)+2)*8}; rsm b = {st, 2048*8}, c = {t, 4096*2*8};
  rr r = fn(&a, &b, &c, n, stop, spos);
  printf("status=%d ret=%lld  t=%lld dep=%lld fr=%llx\n", r.status, (long long)r.bits, (long long)st[HD], (long long)st[HD+1], (unsigned long long)st[HD+2]);
  long base = spos ? 1024 : 0;
  for (long i = 0; i < 4; i++) if (t[2*i]) printf("dummy %ld: %016llx %lld\n", i, (unsigned long long)t[2*i], (long long)t[2*i+1]);
  for (long i = base; i < st[HD]; i++) printf("rec %ld: %016llx %lld\n", i, (unsigned long long)t[2*i], (long long)t[2*i+1]);
  return 0;
}
