// Generic throughput driver for Rul shared-library parsers with the cap_parse C ABI:
//   rul_abi_result_t f(const rul_slice_t *src /*i64 words*/, rul_slice_mut_t *stack /*i64*/,
//                      rul_slice_mut_t *tape /*i64*/, int64_t len)
// Usage: rbench <lib.so> <symbol> <file.json> [seconds=1]
// Prints: "<file> <GB/s median> result=<bits> status=<status>"
// Build:  gcc -O2 -o rbench rbench.c -ldl
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static int cmpd(const void *a, const void *b) { double x = *(double *)a, y = *(double *)b; return x < y ? -1 : x > y; }
int main(int argc, char **argv) {
  if (argc < 4) { fprintf(stderr, "usage: rbench lib.so symbol file [secs]\n"); return 2; }
  void *h = dlopen(argv[1], RTLD_NOW); if (!h) { fprintf(stderr, "%s\n", dlerror()); return 2; }
  fn_t f = (fn_t)dlsym(h, argv[2]); if (!f) { fprintf(stderr, "no symbol %s\n", argv[2]); return 2; }
  double secs = argc > 4 ? atof(argv[4]) : 1.0;
  FILE *fp = fopen(argv[3], "rb"); if (!fp) { perror(argv[3]); return 2; }
  fseek(fp, 0, SEEK_END); long n = ftell(fp); rewind(fp);
  size_t nw = (n >> 3) + 2; uint64_t *s = calloc(nw + 64, 8);
  if (fread(s, 1, n, fp) != (size_t)n) return 2; fclose(fp);
  static uint64_t st[2048]; size_t tw = 2 * (size_t)n + 2; uint64_t *t = malloc(tw * 8);
  rs a = {s, nw * 8}; rsm b = {st, sizeof st}, d = {t, tw * 8};
  rr r = f(&a, &b, &d, n);
  double t0 = now(); long it = 0; while (now() - t0 < secs / 10) { f(&a, &b, &d, n); it++; }
  long per = it / 4 > 0 ? it / 4 : 1; double rates[4096]; int k = 0; t0 = now();
  while ((now() - t0 < secs || k < 5) && k < 4096) {
    double s0 = now(); for (long i = 0; i < per; i++) f(&a, &b, &d, n);
    rates[k++] = (double)n * per / (now() - s0) / 1e9;
  }
  qsort(rates, k, sizeof(double), cmpd);
  printf("%s %.3f result=%lld status=%d\n", argv[3], rates[k / 2], (long long)r.bits, r.status);
  return 0;
}
