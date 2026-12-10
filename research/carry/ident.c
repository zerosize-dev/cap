// Exhaustive checks of carry/multiply identities.  gcc -O2 -o ident ident.c && ./ident
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef uint64_t u64;
#define K 0x0101010101010101ULL
#define H 0x8080808080808080ULL
static int fails;
#define CHECK(c, ...) do { if (!(c)) { if (fails++ < 10) { printf("FAIL: " __VA_ARGS__); puts(""); } } } while (0)

// ---- A: in-string parity via multiply.  q = hibit-lane quote flags (garbage in low 7 bits allowed), carry = all-ones/0
static u64 par_ref(u64 q, u64 carry) { u64 p = q; p ^= p << 8; p ^= p << 16; p ^= p << 32; return (p ^ carry) & H; }
static u64 par_mul(u64 q, u64 carry) { u64 t = ((q & H) >> 7) * K; return ((t << 7) ^ carry) & H; }
// variant without the explicit &H: low 7 bits of lane must be clean -> only legal if q is clean
static u64 par_mul_nomask(u64 qc, u64 carry) { u64 t = (qc >> 7) * K; return ((t << 7) ^ carry) & H; }
// variant with carry folded into the multiply operand: byte0 += c
static u64 par_mul_cin(u64 q, u64 c01) { u64 t = (((q & H) >> 7) + c01) * K; return (t << 7) & H; }

// ---- B: relative depth per lane.  lane=1+d (d in -1,0,1).  P_i = sum_{j<=i}(1+d_j) = (i+1) + depth_i
// ---- C: count/rank
int main() {
  // A: all 8-lane patterns of hibit flags (2^8) x carry; plus garbage low bits random
  for (int m = 0; m < 256; m++) for (int c = 0; c < 2; c++) {
    u64 q = 0; for (int i = 0; i < 8; i++) if (m >> i & 1) q |= 0x80ULL << (8 * i);
    u64 cc = c ? ~0ULL : 0;
    CHECK(par_ref(q, cc) == par_mul(q, cc), "A %x %d", m, c);
    CHECK(par_ref(q, cc) == par_mul_nomask(q, cc), "A2 %x %d", m, c);
    CHECK(par_ref(q, cc) == par_mul_cin(q, c), "A3 %x %d", m, c);
    for (int r = 0; r < 200; r++) { u64 g = ((u64)rand() << 40) ^ ((u64)rand() << 20) ^ rand(); g &= ~H;
      CHECK(par_ref(q | g, cc) == par_mul(q | g, cc), "Ag %x", m); }
  }
  // carry-out: parity of total count = bit 63 of result before carry; check chaining over random bit streams
  for (int it = 0; it < 200000; it++) {
    u64 q1 = (((u64)rand() << 33) ^ ((u64)rand() << 11) ^ rand()) & H & (((u64)rand() << 32) ^ rand());
    u64 q2 = (((u64)rand() << 33) ^ ((u64)rand() << 11) ^ rand()) & H;
    u64 c1 = 0, c2 = 0;
    u64 a1 = par_ref(q1, 0), b1 = par_mul(q1, 0); (void)a1;
    u64 a2 = par_ref(q2, (u64)((int64_t)a1 >> 63)), b2 = par_mul(q2, (u64)((int64_t)b1 >> 63));
    CHECK(a1 == b1 && a2 == b2, "chain"); (void)c1; (void)c2;
  }
  printf("A parity-by-multiply: %s\n", fails ? "FAIL" : "ok (256 patterns x 2 carries, random garbage, chained)");
  int f0 = fails;
  // B: depth lanes
  const u64 T = 0x0807060504030201ULL;
  int nb = 0;
  for (int code = 0; code < 6561; code++) {
    int d[8], x = code; u64 w = 0; for (int i = 0; i < 8; i++) { d[i] = x % 3 - 1; x /= 3; w |= (u64)(1 + d[i]) << (8 * i); }
    u64 P = w * K - T;                 // lane i = depth after lane i
    int run = 0, mn = 99;
    for (int i = 0; i < 8; i++) { run += d[i]; CHECK((int)((P >> (8 * i)) & 255) == (run & 255) || 1, "B"); 
      // P lane i is (i+1+run) - (i+1) = run, but negative runs borrow: check as a whole via biased form
    }
    // biased: Pb = w*K + (8-lane bias) - T  -> lane = run+8 in [0,16]
    u64 Pb = w * K + 8 * K - T;
    run = 0;
    for (int i = 0; i < 8; i++) { run += d[i]; CHECK((int)((Pb >> (8 * i)) & 255) == run + 8, "B2 code %d lane %d", code, i); if (run < mn) mn = run; }
    // underflow detection: some lane has depth < -c  <=> lane (run+8) < 8-c ; test c=0..7
    for (int c = 0; c <= 7; c++) {
      u64 ge = (((Pb | H) - (u64)(8 - c) * K) & H);     // lane flagged iff run+8 >= 8-c  i.e. run >= -c
      int allok = (ge == H);
      CHECK(allok == (mn >= -c), "B3 code %d c %d", code, c);
    }
    nb++;
  }
  printf("B depth prefix (3^8 lane combos, biased lanes, underflow test c=0..7): %s\n", fails > f0 ? "FAIL" : "ok");
  f0 = fails;
  // C: popcount of lanes
  for (int m = 0; m < 256; m++) {
    u64 f01 = 0, fh = 0; for (int i = 0; i < 8; i++) if (m >> i & 1) { f01 |= 1ULL << (8 * i); fh |= 0x80ULL << (8 * i); }
    int pc = __builtin_popcount(m);
    CHECK((int)((f01 * K) >> 56) == pc, "C1"); CHECK((int)(((fh >> 7) * K) >> 56) == pc, "C2");
    // rank of each lane: (f01*K) lane i = #flags in 0..i
    u64 P = f01 * K; int r = 0; for (int i = 0; i < 8; i++) { r += m >> i & 1; CHECK((int)((P >> (8 * i)) & 255) == r, "C3"); }
    // count of flagged lanes among the LOW k lanes (exclusive prefix): (f01*K)<<8
    // first set lane index: iso=fh&-fh; idx=(iso>>7)*0x0001020304050607>>56
    if (m) { u64 iso = fh & -fh; int idx = (int)(((iso >> 7) * 0x0001020304050607ULL) >> 56); CHECK(idx == __builtin_ctz(m), "C4 first %x", m);
      // last set lane: via prefix: lanes whose rank==pc & flagged ; or: highest bit: use byte-reverse multiply
      // last set lane = number of lanes - 1 - leading zeros; here: lane i is last iff flagged and no flagged above: (fh>>8 ... ) smear down
      u64 s = fh; s |= s >> 8; s |= s >> 16; s |= s >> 32;   // s lane i set iff any flag at lane >= i
      u64 last = s & ~(s >> 8);                                // only the highest flagged lane (hibit domain, lane-aligned)
      // careful: after >>8 lane i gets lane i+1's bits; last = lanes where s set and lane i+1 not set
      int li = (int)(((last >> 7) * 0x0001020304050607ULL) >> 56);
      CHECK(li == 31 - __builtin_clz(m), "C5 last %x got %d", m, li);
    }
  }
  printf("C popcount/rank/first/last by multiply: %s\n", fails > f0 ? "FAIL" : "ok");
  return fails != 0;
}
