// usage: mi_ref lib.so file  -> compares kernel result (bits) with the per-word reference
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
int main(int argc, char **argv) {
  void *h = dlopen(argv[1], RTLD_NOW); fn_t f = (fn_t)dlsym(h, "s1_index");
  FILE *fp = fopen(argv[2], "rb"); fseek(fp, 0, SEEK_END); long n = ftell(fp); rewind(fp);
  size_t nw = (n >> 3) + 2; uint8_t *s = calloc(nw * 8 + 64, 1); fread(s, 1, n, fp);
  static uint64_t st[2048]; int64_t *t = calloc(2 * n + 8, 8);
  rs a = {s, nw * 8}; rsm b = {st, sizeof st}, d = {t, (2 * n + 2) * 8};
  rr r = f(&a, &b, &d, n);
  long exp = 0; for (long wi = 0; wi < (n + 7) / 8; wi++) {
    uint8_t *p = s + wi * 8; int isd[8]; for (int i = 0; i < 8; i++) isd[i] = p[i] >= '0' && p[i] <= '9';
    int over = 0; for (int i = 0; i + 4 < 8; i++) if (isd[i] && isd[i+1] && isd[i+2] && isd[i+3] && isd[i+4]) over = 1;
    if (over) { exp += 1L << 40; continue; }
    for (int i = 0; i < 8; i++) if (isd[i] && (i == 7 || !isd[i+1])) { int len = 0; while (i - len >= 0 && isd[i-len]) len++; long v = 0; for (int j = i-len+1; j <= i; j++) v = v*10 + p[j]-'0'; exp += v; }
  }
  printf("%s: got %lu exp %ld %s\n", argv[2], r.bits, exp, (long)r.bits == exp ? "OK" : "MISMATCH");
  return (long)r.bits != exp;
}
