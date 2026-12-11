// cmppar base.so par.so [-s] files... : compare cap_parse (base) with cap_parse_par (knob 0 = default K policy).
// -x : exhaustive sweep (every chunk size 1..len); -s : sweep forced chunk size cs=1..len (len<=SWMAX) or step; reports path stats.
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t n; } rs;
typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f0)(const rs*, rsm*, rsm*, int64_t);
typedef rr (*f1)(const rs*, rsm*, rsm*, int64_t, int64_t, int64_t);
int main(int argc, char **argv) {
  void *h0 = dlopen(argv[1], RTLD_NOW), *h1 = dlopen(argv[2], RTLD_NOW);
  if (!h0 || !h1) { fprintf(stderr, "%s\n", dlerror()); return 2; }
  f0 base = dlsym(h0, "cap_parse"); f1 par = dlsym(h1, "cap_parse_par");
  int sweep = 0; long step = 1; int ai = 3;
  while (ai < argc && argv[ai][0] == '-' && argv[ai][1]) { if (argv[ai][1]=='s') sweep = 1; if (argv[ai][1]=='x') { sweep = 1; step = -1; } if (argv[ai][1]=='t') step = atol(argv[ai]+2); ai++; }
  long rh[64]={0}; long files = 0, runs = 0, mism = 0, par_ok = 0, fb = 0, seq = 0;
  for (; ai < argc; ai++) {
    FILE *fp = fopen(argv[ai], "rb"); if (!fp) continue;
    fseek(fp, 0, SEEK_END); long n = ftell(fp); rewind(fp);
    if (n < 1 || n > 16777200) { fclose(fp); continue; }
    size_t nw = (n >> 3) + 2; uint64_t *s = calloc(nw + 8, 8);
    if (fread(s, 1, n, fp) != (size_t)n) { fclose(fp); continue; } fclose(fp);
    uint64_t *st0 = calloc(2048, 8), *st1 = calloc(2048, 8);
    size_t tw = 2 * (size_t)n + 2; uint64_t *t0 = malloc(tw * 8 + 64), *t1 = malloc((tw + 2048) * 8);
    rs a = {s, nw * 8}; rsm b0 = {st0, 2048 * 8}, b1 = {st1, 2048 * 8}, d0 = {t0, tw * 8}, d1 = {t1, (tw + 2048) * 8};
    memset(t0, 0x5a, tw * 8);
    rr r0 = base(&a, &b0, &d0, n);
    long nk = sweep ? n : 1; files++;
    long st_ = sweep ? (n <= 300 ? 1 : n / 200 + 1) : 1; if (step > 1) st_ = step; if (step < 0) st_ = 1;
    long cs0 = 1 + (files * 7) % st_;
    for (long cs = cs0; cs <= nk; cs += (sweep ? st_ : 1)) {
      int64_t knob = sweep ? cs : 0;
      memset(t1, 0xa5, (tw + 2048) * 8); memset(st1, 0, 2048*8);
      if (getenv("V")) { fprintf(stderr, "cs=%ld\n", cs); }
      rr r1 = par(&a, &b1, &d1, n | (knob << 32), (int64_t)(intptr_t)s, (int64_t)(intptr_t)t1);
      runs++;
      int bad = r0.status != r1.status || r0.bits != r1.bits;
      if (!bad && (int64_t)r0.bits > 0) bad = memcmp(t0, t1, r0.bits * 8) != 0;
      long mode = st1[2040];
      if (mode == 1) par_ok++; else if (mode == 2) { fb++; long rr_=-(long)st1[2041]; if(rr_>=100) rr_=rr_-100+20; else if(rr_<0||rr_>19) rr_=19; rh[rr_]++; } else seq++;
      if (bad) { mism++; if (mism < 20) printf("MISMATCH %s cs=%ld base=%lld/%llx par=%lld/%llx mode=%ld\n", argv[ai], cs, (long long)r0.status, (long long)r0.bits, (long long)r1.status, (long long)r1.bits, mode); }
    }
    free(s); free(st0); free(st1); free(t0); free(t1);
  }
  for(int i=0;i<64;i++) if(rh[i]) printf("fallback reason %d: %ld\n", i>=20? -(100+i-20):-i, rh[i]);
  printf("files=%ld runs=%ld mismatches=%ld par_ok=%ld fallback=%ld seq=%ld\n", files, runs, mism, par_ok, fb, seq);
  return mism != 0;
}
