// Identity D: decode all digit runs (<=4 digits) that START and END inside one aligned 8-byte word, simultaneously.
// Reference: byte loop.  Checks exhaustively over every digit/non-digit lane pattern (256) x random digit values and
// random non-digit bytes (all 256 byte values incl. non-ASCII), plus overlong (>=5) detection.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef uint64_t u64;
#define K 0x0101010101010101ULL
#define H 0x8080808080808080ULL
#define M7 0x7f7f7f7f7f7f7f7fULL
#define E16 0x00ff00ff00ff00ffULL
// returns sum of values of complete runs (start>=lane1 not required; leading run counted only if it starts at lane 0? see below) ;
// out_end[]: per-lane value at run-end lanes (only lane i<7 whose lane i+1 is not a digit).  Leading partial runs are
// included (value of the in-word part) -- the caller stitches them with the carry from the previous word.
static void dec(u64 w, int val[8], int *over) {
  u64 L = w & M7;
  u64 nd = (((L ^ (0x30 * K)) + (0x76 * K)) | w) & H;       // hibit set <=> NOT digit
  u64 D = ((nd ^ H) >> 7);                                   // 0/1 digit flags
  u64 dd = L & (D * 0x0f);                                   // digit values, 0 for non-digits
  u64 a = dd * 0x0a01;                                        // lane i = dd_i + 10*dd_{i-1}  (<=99, convolution without carries)
  // NB dd*0x0a01 = dd + (dd<<8)*10 ; the lane-7 overflow of (dd<<8)*10 leaves the word, fine
  u64 Gp = D & (D >> 8);                                      // lane j: digit j and digit j+1
  u64 ag = a & (Gp * 0xff);
  u64 ae = a & E16, ao = (a >> 8) & E16, ge = ag & E16, go = (ag >> 8) & E16;
  u64 vE = ae + (ge << 16) * 100, vO = ao + (go << 16) * 100;
  // lane 2j value in vE 16-bit lane j; lane 2j+1 in vO lane j
  u64 run5 = D & (D >> 8) & (D >> 16) & (D >> 24) & (D >> 32);   // lane i: i..i+4 all digits -> overlong run (>=5)
  *over = run5 != 0;
  for (int i = 0; i < 8; i++) val[i] = (i % 2 == 0) ? (int)((vE >> (16 * (i / 2))) & 0xffff) : (int)((vO >> (16 * (i / 2))) & 0xffff);
}
int main() {
  long bad = 0, tot = 0;
  for (int m = 0; m < 256; m++) for (int r = 0; r < 4000; r++) {
    uint8_t b[8]; for (int i = 0; i < 8; i++) { if (m >> i & 1) b[i] = '0' + rand() % 10; else { do b[i] = rand(); while (b[i] >= '0' && b[i] <= '9'); } }
    u64 w; for (int i = 0; i < 8; i++) ((uint8_t *)&w)[i] = b[i];
    int val[8], over; dec(w, val, &over);
    int ov = 0;
    for (int i = 0; i < 8; i++) {
      // reference value of the in-word run ending at lane i (digits from run start max 4 back)
      if (!(m >> i & 1)) continue;
      int len = 0; while (i - len >= 0 && (m >> (i - len) & 1)) len++;
      if (len >= 5) ov = 1;
      if (len <= 4 && i < 7 && !(m >> (i + 1) & 1)) {            // a run-end lane with run of len<=4: value must be exact
        int v = 0; for (int j = i - len + 1; j <= i; j++) v = v * 10 + (b[j] - '0');
        tot++; if (val[i] != v) { if (bad++ < 5) printf("bad m=%02x lane %d got %d want %d\n", m, i, val[i], v); }
      }
      if (len <= 4 && i == 7) { int v = 0; for (int j = i - len + 1; j <= i; j++) v = v * 10 + (b[j] - '0'); tot++; if (val[i] != v) { if (bad++ < 5) printf("bad7 m=%02x\n", m); } }
    }
    if (ov != over) { if (bad++ < 5) printf("overlong flag mismatch m=%02x ov=%d got=%d\n", m, ov, over); }
  }
  printf("D multi-short-int decode: %ld run-ends checked, mismatches=%ld\n", tot, bad);
  return bad != 0;
}
