// Correctness checker for stage-1 indexers (cap_parse-like C ABI).
// Reference: byte-at-a-time state machine, positions of: , : [ ] { } outside strings, the OPENING quote
// of each string, and the first byte of every scalar token (maximal run of non-ws non-structural non-quote
// bytes outside strings).  Usage: s1check lib.so sym file.json [maxdiff]
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
static long ref(const uint8_t *d, long n, int64_t *out, int scalars) {
  long k = 0; int in = 0; int prev_scalar = 0;
  for (long i = 0; i < n; i++) {
    uint8_t c = d[i];
    if (in) { if (c == '\\') i++; else if (c == '"') { in = 0; } continue; }
    if (c == '"') { out[k++] = i; in = 1; prev_scalar = 0; continue; }
    if (c == ',' || c == ':' || c == '[' || c == ']' || c == '{' || c == '}') { out[k++] = i; prev_scalar = 0; continue; }
    if (c <= 0x20) { prev_scalar = 0; continue; }
    if (!prev_scalar && scalars) out[k++] = i;
    prev_scalar = 1;
  }
  return k;
}
int main(int argc, char **argv) {
  if (argc < 4) return 2;
  void *h = dlopen(argv[1], RTLD_NOW); if (!h) { fprintf(stderr, "%s\n", dlerror()); return 2; }
  fn_t f = (fn_t)dlsym(h, argv[2]); if (!f) { fprintf(stderr, "no symbol\n"); return 2; }
  int scalars = getenv("NOSCALARS") ? 0 : 1;
  FILE *fp = fopen(argv[3], "rb"); fseek(fp, 0, SEEK_END); long n = ftell(fp); rewind(fp);
  size_t nw = (n >> 3) + 2; uint64_t *s = calloc(nw + 64, 8);
  if (fread(s, 1, n, fp) != (size_t)n) return 2; fclose(fp);
  static uint64_t st[2048]; size_t tw = 2 * (size_t)n + 2; int64_t *t = calloc(tw, 8);
  int64_t *r = malloc((n + 8) * 8);
  long rk = ref((uint8_t *)s, n, r, scalars);
  rs a = {s, nw * 8}; rsm b = {st, sizeof st}, d = {t, tw * 8};
  rr res = f(&a, &b, &d, n);
  long got = (long)res.bits; int maxd = argc > 4 ? atoi(argv[4]) : 5;
  int bad = 0;
  if (got != rk) { printf("COUNT MISMATCH got=%ld ref=%ld status=%d\n", got, rk, res.status); bad = 1; }
  long m = got < rk ? got : rk; int shown = 0;
  for (long i = 0; i < m; i++) if (t[i] != r[i]) {
    if (shown++ < maxd) { long p = r[i] < t[i] ? r[i] : t[i]; printf("idx %ld got %ld ref %ld  ctx: ", i, (long)t[i], (long)r[i]);
      for (long j = p > 12 ? p - 12 : 0; j < p + 12 && j < n; j++) { uint8_t c = ((uint8_t*)s)[j]; putchar(c >= 32 && c < 127 ? c : '.'); } puts(""); }
    bad = 1; if (shown > 1000000) break; }
  printf("%s: %s count=%ld %s\n", argv[3], bad ? "FAIL" : "OK", got, scalars ? "" : "(no scalars)");
  return bad;
}
