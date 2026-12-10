# Track: IEEE-754 as an integer/bit-field machine (exact f64 identities on raw JSON words)

VERDICT: **The identities work and are exact, but the idea cannot win.**  A fully exact per-8-byte-word
"needs attention" kernel ('"', '\', <0x20, >=0x80 in any of the 8 bytes) is verified bit-exact (0 false-neg, 0 false-pos) on
every corpus file + 8M-word adversarial stress, and runs at **1.5-1.6 GB/s** (3.0 GB/s if byte 6 is skipped), i.e. no faster than
cap's whole scalar parse on twitter (1.3) and 3-5x *slower* than the in-parser SWAR string scan (5.2 GB/s on long strings).
Worse, even with **free, perfect** flags the scalar consumer gains <= 3.6 % on any corpus file (it loses on long strings), so the
end-to-end result is strictly negative: kernel + consumer = 0.36-1.1 GB/s vs 0.48-5.2 GB/s for the unmodified parser.

All numbers: Ice Lake 2.3 GHz, 1 core, median of >=1 s batches, GB/s of input bytes.  Sources in this directory.

## 1. Setup facts (new ones, on top of columns/NOTES.md)
* Input as a single f64 view (`buf_ro(0)` of an f64 region, `RegionColumn`) is legal and free: `k_copy` = 25-27 GB/s in L2, 11-14 GB/s
  when the file spills (canada/citm).  Raw 8-byte words appear as doubles; ASCII byte 7 < 0x80 => positive double.
* **Buffers passed to c_export must be 8-byte aligned**: a kernel call with `src+7` returns `RUL_ABI_ERR_BAD_PTR` (-2).  So there is no
  way to get a different *byte alignment* of the same data (no sliding-window tricks, no "8 shifted passes testing byte 7 only").
  Consequence: every byte of the word, including byte 6, must be decoded from the word itself.
* Byte layout of a word as a double: sign = bit 63 (byte7.7), exponent = byte7[6:0]<<4 | byte6>>4 (11 bits), mantissa = byte6[3:0] || bytes 5..0 (52 bits).
  Bytes 0-5 live in the mantissa, byte 7 and the high nibble of byte 6 in the *exponent* (only reachable through ordering / exponent arithmetic).
* Numeric order == bit-pattern order for non-negative non-NaN doubles, so "byte7 in [lo,hi)" is the interval test `v >= D(lo<<56) && v < D((hi)<<56)` (D = bits->double).
  Non-ASCII (byte7 >= 0x80) is negative => fails `v > D(0x20<<56 - 1)` => flagged for free.  NaN/Inf (byte7=0x7F, byte6>=0xF0) fail every compare => flagged (conservative; DEL-only words).
* Denormals are the main performance hazard: UTF-8 continuation/lead bytes (0x80-0xBF byte 7, |v| tiny) and control bytes make denormal v; ops on them take microcode
  assists (twitter dropped to 1.4 GB/s).  Fix: clamp `v = Max(v, D(0x20<<56))` first (1 op; those lanes are attention anyway).  Also never use a denormal constant
  (2^-1024 as an Add operand cost 2x on lowercase text; split into 2^-512 twice).

## 2. Identities (all exact, all verified, see section 3)
Notation: `v` = word as double, `u = 2^-53`, `PHI = (2^52+1)*2^-100`, `ONEMU = 1-u`.
1. **ufp (unit in first place) in 3 ops** (Rump): `q = v*PHI; r = q*ONEMU; U = q - r  ==  ufp(v) * 2^-100`  (exact power of two, no Abs needed, sign of q > r).  Candidate (phi, 1-u) pairs
   were brute-forced over all 2046 exponents + edge mantissas (`ufp_test.c`): only phi = 2^52+1 with (1-2^-53) is exact (0 / 397200 bad); 2^53+2 and 2^52+2 fail.  The 2^-100 pre-scale (folded into PHI) avoids overflow of `v*2^52` for byte7 >= 0x7D.
2. **Exact normalisation / bit-field extraction**: `t = v / U  (== 2^100 * 1.m, exact, power-of-two divisor)`, then `m' = Fma(t, 2^-48, -(2^52) - K)` = `mantissa_int - K` exactly (single rounding of an exact integer < 2^53).
   With K = 0x202020202020 the *digits of m' in base 256* are `byte_j - 32` for bytes 0..5 (borrow-free iff all bytes >= 32).
3. **Digit extraction without bit ops**: `f_j = Floor(m' * 2^-8j)` (exact scale + Floor, works for negative m' too), `d_j = Fma(f_{j+1}, -256, f_j)` in [0,255] = floor-mod digit.  `f_6` = low nibble of byte 6 (n6) (+ borrow).
   3 ops / byte.  Verified `dm`, `db0..5`, `dd0..5`, `dn6` kernels digit-exact on 6.1M stress words + corpus.
4. **Range test for [32,127] with ONE max**: all `d_j <= 95` <=> all bytes in [32,127] (the lower bound is free because digits are >= 0; subtracting K folded into the Fma constant). `Max` accumulate, 1 op/byte (was 2 with Min+Max).
5. **Product-of-differences detector**: `Q_j = Fma(d, d-62, 120) = (d-2)(d-60)` (zero iff byte == '"' or '\\'), `P = prod Q_j`, quiet iff `P*P > 0` (squared to avoid sign issues; max |P| ~ 1e29, no under/overflow; NaN lane => compare false => flagged).  3 ops / byte.
6. **Byte 7 by order**: quiet iff `v > D(0x20<<56 - 1)` and `|v - mid22| > hw22` and `|v - mid5C| > hw5C`, with mid/hw the *value* midpoint/half-width of [D(c<<56), D((c+1)<<56)) (the interval is 2^16 wide, so the value midpoint is not the bit midpoint — an early bug that the stress test caught: 3 false-neg on random data).  Sub+Abs+Gt per exclusion.
7. **High nibble of byte 6 (hidden in the exponent)**: binary long division of the exponent in the exponent domain.  y = U (power of two); for S in 1024,512,...,16: `m1 = y > 2^(S-612)`, `m2 = y < 2^(S-611)` (exact complement for a power of two),
   `y *= Select(m1,2^-S)+Select(m2,1)`  ->  after 7 steps y = 2^(e' -1123), e' in [512,527], `hh = y*2^611 = 2^(e mod 16) = 2^(byte6>>4)`.  `(2^-S - 1)` is only exact for S<=53 so the cheaper Fma form `y + y*(2^-S-1)` is NOT usable (first attempt returned 0).  6 ops / step = ~44 ops: this is what halves the kernel speed.
   Then byte 6 bad iff `hh` not in [4,128] or `cv = 16*hh + n6` in {66 ('"'), 524 ('\\')}: `Q6 = Fma(cv, cv-590, 66*524)` folded into P.
* Tried/rejected: Ln/Exp (x87 per lane, slow); Veltkamp split alone (gives low bits only in units of the unknown ulp - needs ufp anyway); 8 shifted-alignment passes (alignment guard, see above); magic-constant rounding instead of Floor (nearest not floor, no bias representable); lane-count packing (below).

## 3. Verification (against a C reference, every corpus file)
`fverify.c` (debug kernels + partial flags), `fverify2.c` (full-word flag: attention iff any of 8 bytes in {34,92,<32,>=128}), `dbgh.c` (exponent nibble), inputs: all 25 files of bench/data, 8M-word `mkstress.c` file (60 % attention, bytes drawn from
{0x1f,0x20..0x23,0x5b..0x5d,0x7e,0x7f,0x80,0x00,0x01,0xff,0x0a,0x7b,0x7d} + random), 1M random words.
* digits `dm`,`db0-5`,`dn6`,`dd0-5`, `dhh`: **0 mismatches** over all words with byte7 in [0x20,0x7E] (6.1M stress words; all corpus files).
* `flagA/A2/A3` (bytes 0-5,7): 0 false-neg everywhere; false-pos = 0 on every corpus file, 283/8M on stress (DEL/Inf neighbourhood + the boundary rounding of the Abs-distance test), conservative.
* `flagFull` (all 8 bytes): **0 false-neg, 0 false-pos** on all 25 corpus files, the stress file (8M words) and the random file.
* Consumer correctness: `cap_flags.rls` (copy of src/cap.rls whose scan_string skips a word when flag > 0.5; new f64 region slot 5, `cap_parse` gets one more buffer) produces a **byte-identical tape and result** to src/cap.rls on all 14 files tried (ebench.c).

## 4. Numbers
(a) Kernel alone (cbench, 8-byte words in -> f64 flag out, 1 = quiet, 0 = attention; ~op counts are column nodes per 4 words):
| kernel | ops | twitter | citm | canada |
|---|---|---|---|---|
| k_copy (view only) | 2 | 23-27 | 11-14 | 11-14 |
| flag7: byte 7 only (3 interval tests) | 14 | 14.6 | 14.2 | 10.6 (memory bound) |
| norm: ufp + Div + Fma (m' only) | 6 | 11 (memory bound; Div is NOT the bottleneck) | 11 | 11.7 |
| flagA3: bytes 0-5,7, unsound for byte 6 | 63 | 3.1 | 3.0 | 3.1 |
| **flagFull: all 8 bytes exact** | 115 | **1.6** | **1.57** | **1.52** |
Compute-bound at ~2.6 column ops/cycle; throughput = 4 words * 8 B * 2.3e9 * 2.6 / ops.  Pre-clamp (denormal) version of flagA: twitter 1.4 GB/s.

(b) End-to-end vs scalar SWAR parser (ebench.c; "consumer(ideal)" = cap_flags.rls fed with C-reference flags, i.e. kernel time excluded and free; "full+consumer" = 1/(1/consumer + 1/kernelFull), still ignoring the 2nd C call and the f64 output traffic):
| file | quiet words | cap today | consumer(ideal flags) | kernelFull | kernel+consumer |
|---|---|---|---|---|---|
| twitter | 31 % | 1.313 | 1.315 | 1.53 | 0.71 |
| citm | 55 % | 1.107 | 1.098 | 1.53 | 0.64 |
| canada | 100 % | 0.479 | 0.468 | 1.53 | 0.36 |
| gsoc-2018 | 82 % | 2.393 | 2.409 (best file seen: +3.6 % in another run) | 1.61 | 0.96 |
| 60 x 20 KB strings (best case) | 100 % | **5.18** | 5.00 | 1.47 | 1.13 |
| 4000 x {300 B,20 B} strings | 87 % | 2.50 | 2.59 | 1.51 | 0.95 |
(other files: github_events 1.50/1.50, semanticscholar 1.51/1.53, update-center 1.34/1.36, instruments 1.13/1.15, random 0.60/0.63, marine_ik 0.45/0.45, mesh 0.44/0.44, numbers 0.55/0.55 — never more than +4 %.)
Why: the in-parser string scan is already ~12 nodes + loop control per 8 bytes (5.2 GB/s on long strings, 1.8 cycles/byte... i.e. ~3 cycles per word); the flag consumer needs RegionLoad(f64) + CmpGt + If + advance + the same budget/loop machinery, which is *not cheaper*.  Strings in the corpus are short, so most
time is in record/tape work, not in scanning (BOUND.md).

## 5. Can flags be packed (several words per crossing)?  No.
* Column ops are lane-local; there is no cross-lane op except whole-region ReduceSum/Min/Max and no per-block reduction, so 4-8 flags can't be merged into one f64 in the kernel (the only available neighbours are other *slots*, which cannot alias the input).
* One f64 per word out => 16 B of traffic per 8 B of input and one scalar crossing (load + compare + branch, ~4 nodes) per word, already ~ the cost of the SWAR test it would replace.
* A richer output (per-byte class weights: `sel(eq(byte,c), 2^j)` summed) costs ~5 more column ops per byte (kernel ~1 GB/s) and still needs Cast + a bit-position LUT scalar side: no.

## 6. What survives
* Exactness tools are real and cheap *for what they are*: ufp (3 ops), exact normalisation (Div is cheap, ~free), digit extraction (3 ops/byte), interval tests on byte 7 (14 ops/4 words = 11-14 GB/s, memory bound), count of a class over a whole region (ReduceSum).  Useful for bulk reductions/validation checksums over a region (e.g. "does the file contain any control char / any non-ASCII" at ~3 GB/s with byte 6 skipped is NOT sound; sound version 1.5 GB/s).
* Nothing here reduces per-record scalar work, which is where the parser spends its time.

## 7. Files / reproduce
kgen.py (column-kernel emitter), gen_flag.py (all kernels -> flag.rls), ufp_test.c (brute force of ufp formulas), fverify.c / fverify2.c / dbgh.c / dbgfn.c (verification), mkstress.c (adversarial words), cbench.c (kernel throughput; copied from columns/),
cap_flags.rls (src/cap.rls + flag-skip in scan_string; generated by the python snippet logic described in section 3: slot 5 f64 region, proofs 900-903, 9 nodes after `$s_wi`), ebench.c (end-to-end driver).
```
python3 gen_flag.py && ../tools/build.sh out flag flag.rls ; ../tools/build.sh out capf cap_flags.rls ; ../tools/build.sh out cap ../../src/cap.rls
gcc -O2 -o fverify2 fverify2.c -ldl && ./fverify2 out/libflag.so ../../bench/data/twitter.json full
gcc -O2 -o cbench cbench.c -ldl && ./cbench out/libflag.so k_flagFull ../../bench/data/twitter.json rm w 1
gcc -O2 -o ebench ebench.c -ldl && ./ebench out/libcap.so out/libcapf.so out/libflag.so ../../bench/data/twitter.json 1
```
