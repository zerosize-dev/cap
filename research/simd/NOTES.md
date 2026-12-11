# research/simd: two-stage / fused designs on the vendored compiler's byte-SIMD ops

> The vendored, SIMD-extended Rul compiler these Rul probes need was removed from the tree in the commit after 2622cbd.
> Restore it with `git checkout 2622cbd -- vendor` to rebuild the `.rls` probes here. The C probes in `cref/` do not need it.

All numbers in GB/s, best of 5 × 0.3 s (`bm.sh`), on the shared Ice Lake VM. Run-to-run noise is about ±5%.

| rung | what | twitter | citm | gsoc | canada |
|---|---|---|---|---|---|
| S1cls (AVX2 codegen) | stage-1 masks + popcount | 2.62 | 3.17 | 2.71 | 2.98 |
| S1cls (AVX-512BW codegen) | same | 5.94 | 6.62 | 5.05 | 7.16 |
| S1pos (AVX-512BW) | + write every event position | 3.10 | 4.02 | 4.26 | 2.81 |
| S2 | fused: consume events in place → structure-only tape (no validation, no numbers) | 1.61 | 2.00 | 3.15 | 1.27 |
| S3 | S2 with one event per string (closing quote found from the quote mask) and no `:`/`,` events | 2.01 | 2.28 | 3.01 | 1.57 |
| S3 + spill forwarding | emitter | 2.21 | 2.56 | 3.15 | 1.87 |
| S3 + BMI2 shifts | emitter | 2.34 | 2.67 | 3.41 | 1.95 |
| S3 + loop fuel in memory | emitter | 2.49 | 2.78 | 3.53 | 2.08 |

simdjson, full parse with validation: twitter ~4.9, citm ~5.0, gsoc ~5.1, canada ~1.3.

## Takeaways

- Stage 1 is no longer the limit: with AVX-512BW, classification runs faster than simdjson's whole parse.
- Stage 2 is the limit. Even a tape writer with no validation spends about 15 cycles per record on
  twitter. The causes are emitter quality and the per-event dispatch:
  - spills of single-use temporaries once the 10 allocatable GPRs are taken by pinned locals and
    loop counters;
  - a bounds check on every region access, with the base and length reloaded from `[r15+..]`;
  - an 8-instruction byte load, because the src region is i64 words;
  - variable shifts that went through `rcx`.
- The emitter fixes so far give the existing `src/cap.rls` +2–5% as well.

## Round 2: more emitter work, number path, and C ceilings

New in the vendored compiler: `MulHiU`, `ByteLoad64`, `BitsF64`, and an AVX-512 window cache, which
makes S1cls 8–9 GB/s. Innermost loops keep their fuel counter in a register. `RUL_RA_DEBUG` prints
every allocator spill.

Same-run comparison (rbench median GB/s; this VM was ~20% slower than in round 1 at the time).
Each C file implements the same algorithm and was built with `gcc -O2 -march=native`, in `cref/`:

| file | Rul S4 (structure only) | C s4.c (same algo) | C s7.c (two-pass, grammar-driven) | simdjson (full parse) |
|---|---|---|---|---|
| twitter | 2.74 | 3.74 | 3.32 | 3.86 |
| citm | 3.25 | 4.36 | 3.24 | 3.50 |
| canada | 2.26 | 3.24 | 2.55 | 1.00 |

Number path (S8 = S4 plus exact numbers and literals: SWAR digits, Clinger via `Div` + `BitsF64`,
Eisel-Lemire via `MulHiU`):

| canada | GB/s |
|---|---|
| Rul S8 | 0.55 |
| C s8.c | 0.73–0.75 |
| C s8.c without Eisel-Lemire (bits wrong) | 0.92 |
| src/cap.rls | 0.66 |
| simdjson | 1.00 |

Findings:

1. The Rul backend runs at ~70–75% of gcc on the structure loop. On the number path the gap is
   larger: S8 executes about 575 x86 instructions per canada number. The allocator gives temporaries
   only 3 GPRs (7 go to pinned locals); everything else spills, and mask results are materialised
   with `setcc`. Changing `RUL_MAX_PIN` does not help. That points to the linear-scan design itself:
   it never evicts a long-lived value and only spills the new one.
2. The algorithms are not good enough yet, even in C:
   - the fused stage 2 (s4.c) beats simdjson's whole parse on citm and canada, but only for
     structure;
   - with numbers, C s8.c reaches 0.75 on canada, below simdjson's 1.00. The SWAR digit chain plus
     the branch between Clinger and Eisel-Lemire costs ~34 cycles per number in C.
3. To beat simdjson, both need to happen:
   - a much better number algorithm (one with fewer data-dependent branches, or batched);
   - a backend whose register allocation is close to gcc's: a real linear scan with eviction and
     splitting, or a Cranelift-based backend for scalar functions.

## Round 3: new algorithms for stage 2 (C ceilings, canada GB/s, same-session simdjson 0.97-1.00)

| probe | idea | gcc | clang |
|---|---|---|---|
| s8.c | ordered fused stage 2, SWAR numbers (round 2 best) | 0.71-0.75 | 0.75-0.80 |
| s9.c | mask-driven branch-free number assembly | 0.64-0.66 | |
| s10.c | class-separated, rank-addressed tape: slot = base + 2*popcount(V & below(i)); scalars, strings and brackets in separate loops; container counts from comma prefix popcounts | 0.59-0.62 | |
| s11.c | s10 + stage-interleaved batch number conversion (8 numbers per stage) | 0.77-0.86 | 0.90-0.91 |
| s12.c | s11 with SIMD digit gather (vpcompressb drops the dot, vpermb right-aligns, maddubs/madd reduce) | 0.81-0.84 | 0.84-0.88 |
| s13.c | block digit stream: one vpcompressb per block, numbers as runs in the stream | 0.65-0.69 | |

- The class-separated layout alone (s10) is slower. It only pays once number conversion is batched,
  because all numbers become independent work. s11 then gains 30% over s10.
- s11 with no number conversion at all runs at 1.9 GB/s. Conversion is ~60% of the time.
  In s12: gather ~1.0 ms, Eisel-Lemire ~0.3 ms, out of 2.7 ms per parse.
- s13 is slower. The per-number 128-bit window bookkeeping costs more than the gather it removes,
  and loads from a just-compressed stream likely miss store forwarding.
- valgrind's branch simulator said s10 cut mispredicts 3x, yet s10 is slower on this CPU. Don't trust it for design choices.
- thash.c / tdiff.c: tape hash and number-entry diff between two libs. s11/s12/s13 number entries equal s8's.

### Round 3b: batched conversion that wins on number-heavy files (C ceilings, clang -O3)

Method: `cref/cmpr.sh FILE N sj LIBS...` runs simdjson and the probes back to back, pinned to one core.
Each probe is reported as the median of its per-round ratio to simdjson. This VM's clock drifts by up to 40%
between runs, so only same-round ratios are meaningful. Correctness:
- `ncheck` compares every number on the tape bit-exact with strtod/strtoll (all 22 bench files);
- `tcheck.py` decodes the whole tape and compares it with `json.load`;
- `edge.py` covers grammar edge cases and 20k random numbers.
All pass for s16-s22.

| probe | idea | canada | gsoc | numbers | twitter | citm | mesh | marine_ik |
|---|---|---|---|---|---|---|---|---|
| s16 | s14 + general slow path (any JSON number) | x1.18 | x1.10 | x1.03 | x0.88 | x0.64 | x0.84 | x0.80 |
| s19 | ordered fused structure loop (s8) + batched conversion + comma-prefix container counts | x1.21 | x1.16 | x1.02 | x0.85 | x0.63 | x0.80 | x0.76 |
| s20 | s19 + long integers (8-19 digits) in the same 3-group layout | x1.12-1.21 | x1.13 | x1.00 | x0.94 | x0.87 | x0.85 | x0.74 |
| s22 | s20 with fully transposed AVX-512 conversion (lane = number, vector Eisel-Lemire) | x1.18 | x1.16 | x1.08 | x0.99 | x0.80 | x0.75-0.79 | x0.73-0.77 |

Findings:
- Batching number conversion (NB=32..128 per batch, each stage run over all numbers) is the main lever.
  It turns the dependency chain of each number into ILP across numbers. NB=8 is too small (canada x0.85); NB>=64 is best.
- The zmm digit reduction (maddubs/madd/pmuludq over 8 numbers) beats SWAR conv8 once batches are large.
  The "dot-blend window" (s17/s18) is correct but slower: ~130 scalar instructions per number, or 15 gathers when vectorized.
- Fully transposed AVX-512 conversion (s21/s22) is correct but not faster. llvm-mca: ~230 zmm uops per 8 numbers.
  512-bit ops issue on only p0/p5, so it costs ~12 cycles per number, the same as the scalar batch.
- Structure-only floors: citm x1.16, twitter x1.09, mesh x3.2, marine_ik x2.2 of simdjson. The remaining losses on
  mesh/marine_ik/citm are conversion cost for many short numbers (~8-10 ns each, vs ~6 ns needed).
- Caveat: these probes do not yet validate UTF-8 or the full grammar (commas/colons placement); simdjson does.

## Round 4 (s39-s48): element counter, validation cost

Measurement: `cref/cyc.c` runs libraries interleaved in one process and takes min rdtsc cycles per parse (15 rounds x 40 calls).
simdjson is wrapped as `libSJ.so` (`cref/sjfl.cpp`, dom::parser, icelake kernel) so both sides are timed the same way.
Ratios below are simdjson cycles / our cycles (>1 = we are faster).

| file | s42 (no validation) | s44 (full validation) |
|---|---|---|
| twitter | 1.09-1.13 | 0.62 |
| citm_catalog | 1.02-1.05 | 0.58 |
| canada | 1.26 | 1.01 |
| mesh | 1.45-1.47 | 1.18 |
| marine_ik | 1.26-1.45 | 1.06 |
| gsoc-2018 | 1.18 | 0.61 |
| numbers | 1.50 | 1.13 |
| github_events | 1.38-1.47 | 0.68 |
| update-center | 0.99-1.06 | 0.66 |
| instruments | 1.03-1.10 | 0.65 |
| twitterescaped | 1.72-1.75 | 0.62 |
| random | 1.13-1.16 | 0.77-0.80 |

s40/s42: per-frame element counter. Every value event does cc++; open pushes (slot, cc) and resets; close pops.
count = cc for arrays, cc>>1 for objects. This replaces the comma prefix popcounts (2 popcounts + parent RMW per bracket)
and puts citm above simdjson for the first time (-10% cycles on citm, neutral elsewhere).
s39 (flatten all events to a position list, then parse) is slower (0.77 on citm), as s35/s36 were.

s43*: UTF-8 (Keiser-Lemire lookup). Inline with permutes and a per-block branch: twitter +28% (branch mispredicts).
Deferred list of non-ASCII blocks: +21%. Deferred second pass: citm +15% (the re-read misses L2).
Inline, branch-free, prev1..3 from unaligned loads instead of permutes (s43d): twitter +8%, citm +2%. Kept that one.

s44: full validation. JSONTestSuite subset: 95/95 y accepted, 188/188 n rejected. 0 mismatches against a strict Python
reference on 120k+ mutated documents (`gfuzz.py`; out-of-range numbers are rejected, as simdjson does).
- Grammar via "landings": for a token-end mask X and whitespace mask W, ((X<<1)|carry) + W, & ~W puts one bit on
  the next token start after each token end. The add carries across whitespace runs, and the carry-out continues
  into the next block. Three landings (after ':', after ',', after an open bracket) give every token start
  the type of its previous token. Context-free rules are then plain mask algebra: value after value, close after a
  separator, separator after a separator or an open, control bytes.
- Object/array context: per-frame increment (1 in objects, 2 in arrays), so cc & 1 is the expected
  "previous token is ':'" bit for every element. One xor per event checks key/value alternation and that a
  colon never appears in an array. A non-string at a key position is rejected (inc & ~cc).
- Brackets are kind-checked at the close. Escapes (valid set, \u + 4 hex across blocks, surrogate pairing) go
  through a rare out-of-line path. NUL counts as a delimiter only because NUL inside the document is rejected.

Why validation is expensive here: with the fused loop the machine is uop-bound, and every added uop per block costs
about 0.3 cycles per block, independent of dependencies (s46yd adds dummy independent ALU ops: 12 uops/block cost
+3.4 cycles/block on citm). The landings plus rules are ~25 uops/block; the per-event parity is ~3 uops/event.
Things ruled out with experiments: port-5 pressure (s45 bit-plane transpose via gf2p8affine + vpermb + store/loads is
slower: store-forward latency), register pressure (s48 keeps stage-1 state in memory: no change), mispredict flushes of
the next block's stage 1 (s46 batches stage 1 for 16 blocks, then events: no change), code alignment (no change).

A cheaper object check, not yet built: with context-free rules (each colon follows a string and precedes a value) an
object frame with 2m elements has 2m-1 direct separators. If it has exactly m colons and no two colons around one
element, the colons must sit at the odd separator positions, so key/value alternation follows from counts. Colons
per frame can be counted at bracket events (spans between brackets belong to one frame), replacing the per-event
parity. Also: citm has 8.7k empty containers (20% of its events), a fast-path candidate.

## Round 5 (s49-s53): what validation actually costs

Probes: s49 (2-landing grammar check, see round 4 theorem), s50 (16-block batched
event loop), s51 (1-block software-pipelined stage 1: masks for block k+1 are
computed before the event loop of block k), s51u (s51 + branch-free UTF-8),
s52 (cmov carry for landings), s53 (single-copy rotated loop, 7 mask tests).
s42s1 / s51s1 are stage-1-only kernels with a sink so nothing is dead-code eliminated.

cyc cycles (min of 15), simdjson = libSJ:

| probe | citm | twitter |
|---|---|---|
| simdjson | 0.90M | 0.32M |
| s42 (no validation) | 0.89M | 0.29M |
| s49 | 1.45M | 0.56M |
| s51 (pipelined) | 1.29M | 0.50M |
| s51u (+ branch-free UTF-8) | 1.29M | 0.41M |
| s42 stage 1 only | 0.29M | 0.10M |
| s51u stage 1 only | 0.70M | 0.26M |

Findings:
- **Earlier ablations were wrong.** NOLAND and the s50 NOEV split looked like
  "landings cost 470k" or "stage 1 costs 154k". In those builds a carry or counter
  stays at its initial value, so the final `-50` check always fires and clang
  deletes all validation as dead code. Ablations must keep every result live: use
  a sink XOR-ed into the return value.
- Software pipelining stage 1 one block ahead is worth ~11%: its uops are then
  older than the event-loop branches and survive their mispredict flushes.
- The UTF-8 `(hib|uhp)` branch mispredicts on CJK-heavy text (twitter).
  Unconditional UTF-8 costs ~2 cycles/block and saves 15% on twitter.
- Validating stage 1 costs ~26 cycles/block against ~11 without validation. It is
  bound on port 5 (vptestmb, vpshufb, vpermt2b, vpclmulqdq) plus zmm spills.
  Breakdown by ablation (stage-1-only, cycles/block):
  - UTF-8 ~2
  - grammar error ORs ~4
  - landings ~2.5
  - extra tests and structure ~6
- Results are very sensitive to codegen. Fewer tests (s51t/s53) measured slower,
  and gcc 13 is 15-30% worse than clang on every probe. A per-block scalar budget
  cannot reach simdjson on citm (3.2 events per block). Next: vectorize the
  validation across 8 blocks (qword lanes, carry lookahead between lanes).

## Round 6 (s55-s61): token-stream validation, 8-block lane-parallel stage 1

**s56: token-stream grammar (new, all suites + fuzz pass).** Per block, the class
bytes of token starts outside strings are compressed into a small buffer with one
`vpcompressb`. Token starts are brackets, `:`, `,`, opening quotes and scalar
starts. The buffer is checked 64 tokens per vector:
- **pairs:** (previous class, class) is looked up in a 64-entry `vpermb` table;
- **distance 2:** `: x :` is invalid;
- **objects:** the event loop checks that each object owns exactly n/2 colons
  (n even) and each array owns none. Colon prefix counts per block plus a running
  "colons minus accounted" value handle nesting.

Theorem: the pair rules force n-1 separators per frame, and with no two adjacent
colon slots, n/2 colons can only sit at alternate slots, i.e. key/value alternation.
This replaces both landings and the per-event parity. Speed is the same as s51u:
the compress plus buffer costs ~6 cycles/block, about what the landings cost.

**s60: lane-parallel stage 1 (new, all suites + fuzz pass).** 8 blocks per batch:
- Per block, the class bytes go through a `gf2p8affine` tile transpose (data as
  the matrix; a second affine with 0x8040201008040201 fixes the bit order). A
  3-stage `vpermt2b` butterfly, with indices generated by simulation, then gives
  8 zmm planes, qword k = 64-bit mask of block k.
- All mask algebra runs once per 8 blocks.
- Quote prefix-XOR: 2x `vpclmulqdq` + `unpacklo`, then an 8-bit parity scan.
- Landings: carry lookahead across lanes, carries = ((G|P)+G+cin)^(G|P)^G, then one
  masked add.
- Escapes and UTF-8 fall back per batch.

| probe | citm | twitter | canada |
|---|---|---|---|
| simdjson | 0.90M | 0.32M | 4.65M |
| s51u | 1.27M | 0.42M | 4.38M |
| s56 | 1.34M | 0.41M | 4.28M |
| s60 | 1.12M | 0.53M | 4.20M |

s60 is the best validating probe on citm and canada. On twitter it is worse:
26% of its batches contain backslashes and 50% contain non-ASCII, so both
fallbacks run often, and batching itself costs twitter 15-40% even for plain
s42 (s42bN). That last cost is a register-allocation effect of the nested loop,
not lost overlap: batch size 2 costs as much as 16, and interleaving the
per-block stage-1 work with the events (s61) does not recover it.

## Round 7: where the cycles go, and the number lanes

### The cost model holds; the batching penalty does not come from memory
- s62 (stage 1 as a noinline batch function) is about the same as s60. s62s1, stage 1 alone, costs ~1.39x s42s1 on citm,
  so validated stage 1 is now cheap. s62e (s62 with s42's event loop, no parity) is only ~50k cycles faster.
- s63 (noinline event function) and s64 (flat loop, st1batch every 512 B) are both worse.
- s42b{1,2,4,8,16}: batching blocks costs s42 12-15% on citm and 19-46% on twitter.
  - s42m round-trips the masks through memory and is fine, so the penalty is not memory traffic.
  - Spill counts do not explain it either. The cause is still unexplained.
- s65, type-split event loops:
  - Index-slot math: tape slot = t + 2*popcnt(bzhi(ev,i)); container count = (span>>1) - 1 - sum(child span>>1).
  - Correct, about neutral.
- s66, flatten then parse, with closing quotes in the index so string length = ix[1]-p-1: correct but slower.
  - Phase 1 with the flatten costs 618k on citm vs s42s1's 280k.
  - Phase 2 costs 686k, or 335k without numbers.
- s67 (inline SWAR integer fast path, fastint.h) and s68 (queue the raw words, short8 without gathers):
  both correct, neither gains in context.

### Numbers dominate several files
Fused s42 with numbers stubbed (s42nn), in cycles:

| file | s42 | s42nn |
|---|---|---|
| citm | 894k | 676k |
| twitter | 283k | 241k |
| canada | 3.82M | 1.39M |

Isolated cost (nbench, cycles/number): marine_ik 7.4, mesh 8.7, numbers 11.5, citm 13.5, twitter 13.8,
canada ~20, mesh.pretty ~28. The floor, just touching each number and writing its tape slot, is 2-4 cycles/number.

### mesh.pretty: leading zeros are not significant digits
mesh.pretty has ~20k floats like `-0.0095913559198400004`. That has 20 raw digits but only 17 significant ones.
numlong counted raw digits, so all of them went to strtod at ~100 cycles each.

**long8 (long8.h): a vector lane for 8 numbers, tokens up to 31 bytes, any number of leading zeros.**
1. The token after the sign is gathered as 4 qwords per lane.
2. The dot is deleted by a masked one-byte funnel shift.
3. The digit string is right-aligned into a 32-byte field (u0..u3) with a variable byte shift across qwords.
   Leading zeros fall into u0, which must be all zero. Then value = c1*1e16 + c2*1e8 + c3, with c1 < 1000.
4. Floats use a double-double conversion with FMA, with no 128-bit integer multiply:
   - x = (Vh+Vl)*(PH[nf]+PL[nf]), where Vh = (double)V and Vl = V - (uint64)Vh is exact.
   - p = Vh*Ph; e = fma(Vh,Ph,-p); c = fma(Vh,Pl,fma(Vl,Ph,e)); s = p+c; t = c-(s-p).
   - The error is < 2^-103|x|. s is the correctly rounded result unless | |t| - ulp(s)/2 | <= 2^-98|s|,
     or s is a power of two; those rare lanes go to the scalar path.
   - The table is the exact double-double of 10^-k for k = 0..31, built with fractions (ddtab32.h).

Dispatch (s74, ported to the validating s60 as s75):
- short8 → med8 → long8 → strtod.
- In LONGISH mode (canada-type batches), the scalar 2-word numlong runs first. Batches where more than a quarter
  of tokens start with `0.` go straight to long8.

Results, relative to simdjson (<1 = faster):

| parser | mesh.pretty before | mesh.pretty after |
|---|---|---|
| s42 → s74 | 1.35 | 0.79 |
| validating s60 → s75 | 1.46 | 0.90 |

All other files are unchanged within noise. s75 passes vsuite, tcheck, edge, u8test and gfuzz (seeds 61 and 62).

### Things that did not pay
- **s69:** the double-double tail inside scalar numlong. canada goes 20.4 → 16.8 cycles/number in isolation, but
  nothing gains in context.
- **s42y:** 3-word fractions in scalar numlong. Fixes mesh.pretty but costs canada ~4 cycles/number.
- **long8 on canada:** ~20 cycles/number, the same as scalar.
  - llvm-mca shows ~370 instructions per 8 numbers, bound on ports 0 and 5.
  - The qword-lane layout spends 4 ops for every byte-level step.
  - long8t, with ymm loads plus a 4x8 transpose instead of gathers, is no better.
- **numcx:** 2 numbers per zmm, vpcompressb the digits, vpexpandb them into a right-aligned 24-byte field.
  - The vector part is elegant, but per-number scalar validation makes it ~187 instructions per pair. Worse.
- **Lesson:** per-number work in any form costs ~20 cycles/number on long floats. Beating that needs block-level
  number work: grammar checks as bitmask algebra over a 64-byte block, and one vpcompressb of all digits per block
  so that each number is a contiguous range of a compacted digit stream.

### Escapes in the lane-parallel parser (s76-s79)
Ablation found escape *validation* as the cost, not escape detection:
- gsoc has 3908 of 6499 batches with a backslash.
- Removing the escchk loop (s76n) took gsoc from 1.83M to 1.30M cycles.
- A loop that only loads each escaped block and takes a movemask (s77a) still cost ~400k. So the cost was the
  unpredictable per-lane branch inside the 8-lane loop, ~100 cycles per batch, not the arithmetic.

Changes:
- **s76, lane-parallel odd-run escapes.** A lane's carry-out does not depend on its carry-in unless all 64 bytes
  are backslashes. So pass 1 (carry-in 0) gives every carry-out, they shift one lane over (mask << 1 | pe), and
  pass 2 computes the escapes. All-backslash lanes fall back to the serial loop. Correct, neutral on its own.
- **s77, escape validation inlined as masks.** One vpermb lookup gives "valid escape character" and "hex digit".
  - `\u` needs hex at U<<1..4.
  - The carry into the next block is h|h>>1|h>>2|h>>3 with h = U>>60.
- **s78, no per-lane branch and no cross-block state.**
  - `while(m)` over the lanes with escapes: one mispredict per batch.
  - Hex digits that spill into the next block are checked in place (rare), so lanes are independent.
- **s79, surrogate prefilter.** surr() runs only when some `\u` is followed by `d`/`D`, a low surrogate is
  pending, or a `\u` sits at bit 63.

Results (relative to simdjson, validating):

| file | s75 | s79 |
|---|---|---|
| gsoc | 1.24 | 1.05 |
| twitterescaped | 1.71 | 1.38-1.41 |
| other files | | same within VM noise |

All suites pass, plus surtest.py: 10,640 surrogate cases at every block offset, 0 mismatches vs s75.

## Round 8: a SIMD tape writer (stage 2 without a per-event loop)

### Where the batched validating parser loses
- **s82** checks UTF-8 only in blocks with high bytes, or after a block ending in one: twitter about -5%.
  - u8bound.py: 36,300 truncated or invalid sequences at every block and batch offset, 0 mismatches.
- **Sink split of s82** (stage-1-only build s82s1, with all state folded into the return value):
  - twitter: stage 1 187k, events ~374k.
  - s42k: stage 1 105k, events ~193k (fused).
- **Two-phase s82tp** (all masks for the whole file first, then the events) gives the same total as batched.
  The event pass alone:

  | event loop | twitter | citm |
  |---|---|---|
  | s82 (validating) | 355k | 852k |
  | s42 code on the same masks | 304k | 718k |

  The fused s42k hides ~100k+ of its event loop under stage 1; the batched design cannot.
- **Pipelining failed:**
  - s83 (stage 1 of batch b+1 before the events of b): only 3-5%.
  - s80, s81, s84 interleave stage-1 work into the event stream at block granularity: all *worse*.
    s84 reaches twitter 2.3x.
  - On this machine, vector work placed between branchy event loops slows them down.

### ev2/ev3: the tape written by vectors
Events are sparse: ~3 per 64-byte block, ~25 per 512-byte batch. So the scalar event loop's ~10 cycles/event
(branch-bound) is replaced by:
- **2a.** Per block, vpcompressb extracts the event positions, the event chars (classified with one vpermb LUT)
  and the closing-quote positions into flat lists.
- **2b.** Eight events per zmm:
  - word0 comes from a 16-entry qword table indexed by class, plus the position for strings and numbers.
  - The k-th string pairs with the k-th closing quote (compress, subtract, expand), which gives the length.
  - Tape slot = 2 x event ordinal, so both words go out with two contiguous stores after a permutex2var
    interleave. No per-event branches.
  - Numbers are compress-stored into the numbatch queue. Literals are checked per literal lane.
- **2c.** A scalar loop over open/close events only.
  - The count uses the span identity: children = (j_close - j_open - 1) - sum of direct child spans.
  - The open word gets the close slot and the close word gets the open slot.

**Validation without per-event parity (ev3).** The old check needed `cc` at every event. It is replaced by:
1. Stage-1 landings, as before: every token follows exactly one of open, `:`, or `,`.
2. A new landing: every colon must land right after a string's closing quote: `colon & ~land8(SC, ws)`.
3. The per-event colon-preceded bit, extracted with pext into a flat bitstream, has no two adjacent ones.
   - Siblings separated by a nested container are covered by rule 2: a colon after a close is already an error.
4. Per container, own colons = PCP(j) - PCP(jo+1) - (inner colons of child containers), using popcount
   prefix sums over the bitstream. An array needs own == 0. An object needs n even and own == n/2.
   - The first child always follows the open (bit 0). So with no two adjacent ones, n/2 ones force exact
     K:V,K:V alternation, and keys are strings by rule 2.
5. Root: exactly one value and zero own colons.

All suites pass, plus gram.py: 1,763 key/colon/nesting edge cases at block offsets, 0 mismatches vs Python json.

### Results
s86 (always ev3), relative to simdjson:

| file | s82 | s86 |
|---|---|---|
| twitter | 1.65-1.70 | 1.27-1.31 |
| twitterescaped | 1.32 | 1.02-1.07 |
| update-center | 1.14-1.21 | 0.90-0.93 |
| gsoc | 1.05 | 0.93-0.95 |
| semanticscholar | 1.14 | 0.96-0.98 |
| citm | 1.28-1.32 | 1.56-1.57 (worse) |

- s86 loses where open/close events are ≥33% of events (citm 50%, canada, google_maps, repeat).
  2c costs ~4.5 cycles per container event (open/close branch mispredicts).
- A branch-free 2c, cmov on both paths, is worse: the stack store-to-load round trip sits on the dependency chain.
- **s87:** phase 1 counts container and total events (vector popcounts). Phase 2 then picks the validated scalar
  loop when containers are ≥1/3 of events, else ev3. This takes the better of the two on almost every file.

## Round 9 (s88-s90): stage-1 transpose, flat events, number timing (all negative)

Per-call breakdown of s87 on citm (cycles): total 1.24M; stage 1 0.39M; events
0.85M, of which the number batch is 0.17M. SJ total is 0.92M. citm has ~85k
events: 25.9k keys, 14.4k ints, 21.4k containers (x2 events). So the non-number
events cost ~9.6 cycles each and the ints ~12 each.

- **s88: qword transpose instead of the byte butterfly.** Per block, a `vpermb`
  regroups the `gf2p8affine` tile output into plane qwords. Then an 8x8 qword
  transpose (unpack, `vpermt2q`, `vshufi64x2`) replaces the 23-`vpermt2b`
  butterfly. All checks pass, but it is 5-10% slower (citm 1.47 vs 1.35): 32 port-5
  shuffles against 23. The butterfly stays.
- **s89: flat event index (simdjson-style flatten, then one loop).** The positions
  are flattened with 8 unconditional `tzcnt` writes per block, then one loop runs
  over the index array. All checks pass, but citm gets slower (1.66 vs 1.34) and so
  does repeat (1.82 vs 1.42). Per-block loop exits are not the bottleneck; the
  flatten pass is pure extra work.
- **s90n: skip the `vdivpd` in short8/med8 when no lane has a dot.** No change
  (citm numbers 172k vs 188k, within noise). The divide is off the critical path.
- Stage-1 validation cost, measured again: s42s1 citm 275k / twitter 99k against
  s82s1 386k / 187k.
- s42k (non-validating) beats SJ on every small loser: repeat 0.78, tree-pretty
  0.95, instruments 0.89, random 0.89, github_events 0.76, twitter_api 0.86. The
  remaining gap is the cost of validation, split between stage 1 (~110k on citm)
  and the event loop (~120k).
- s87n/tdrvn.py: the `TNB` timer around `numbatch`; the driver prints (events-only,
  numbers) cycles.

## Round 10 (s91-s102): measurement, UTF-8, layout, number lanes

**Measurement.** The VM is noisy: the ratio to SJ drifts by ±0.05 between runs,
and libraries loaded into the same `cyc` process disturb each other. Identical
copies agree within ±0.02 in one run. `rel2.sh R libs...` runs SJ, S87 and the
candidates in one process R times and reports geomeans against S87 and against SJ.
Only compare within the same run.

Results (geomean over the 22 files, against S87 in the same process):

| build | change | vs S87 | vs SJ |
|---|---|---|---|
| s94 | masked tail load + unrolled branch-free UTF-8 for interior batches | 0.995-0.997 | 1.02-1.03 |
| s96 | scalar event loop moved to a noinline function | 1.023 | 1.054 |
| s99 | branch-free strings/numbers/literals (class tables), branch only on containers | gmaps 1.8, citm 1.25 | worse |
| **s100** | s94 + ev3 noinline | **0.990** | **1.0165** |
| s101 | s100 + land8 carries via ternlog + vpmovq2m (off port 5) | 0.996 | 1.023 |
| s102 | numbers parsed inside ev3 2b per 8-event group (short8v, no scatter) | much worse | instruments 1.47 |

Details:
- **UTF-8 (s93/s94).** The per-block `while(need)` loop cost ~10 cycles/block on
  Cyrillic or CJK text (repeat, random). Doing all 8 blocks unconditionally when any
  high byte is present costs ~5. s94 merges the two lookups on the previous byte
  into one 128-entry `vpermi2b` (`U1F`), with ASCII forced to `TL`.
- **New test: u8big.py.** Docs of up to ~5 KB with UTF-8 sequences at every block
  offset, so the interior-batch path runs. A build that drops the check shows 2492
  mismatches out of 6000; s94/s100 show 0.
- **s91: chunked interleave** (stage 1 for 8 KB, then that chunk's events; ev3 made
  resumable in ev3i.h). Neutral. Picking the mode from the first chunk is wrong for
  citm and semanticscholar.
- **s96 vs s100: code layout moves files by 2-4%.** Moving ev3 out of line speeds up
  the ev3-mode files (random 0.94, update-center 0.96, timeline 0.97). The
  scalar-mode files slow down by 2-4% with no code change. `-falign-loops` is noise.
- **ev3 phase times** (cycles, 2a / 2b / 2c):
  - instruments: 33k / 71k / 14k; stage 1 46k; total 190k against SJ 143k
  - twitter: 87k / 108k / 26k
  - random: 84k / 167k / 58k
- **s99.** The branch-free loop spills heavily. Feeding branches from a
  class-table load adds latency, and container-heavy files get much slower.
- **s102.** The 8-event groups hold one or two numbers each, so the per-group
  gathers and the divide waste most lanes. Compacting numbers (numbatch) is better.

## Round 11 (s103-s110): fused landings, first validating build under simdjson

**Where the gap was.** libSJS1.so (sjb/sjs1.cpp) runs only simdjson's icelake
stage 1, through `dom_parser_implementation::stage1`. Cycles, simdjson stage 1
against our phase 1:

| file | simdjson stage 1 | our phase 1 |
|---|---|---|
| citm | 298k | 358k |
| twitter | 119k | 168k |
| random | 122k | 178k |
| instruments | 35k | 45k |

Our event phase is level with simdjson's stage 2 (minus its stage 1), or faster:
apache, github and random win, citm and instruments lose. So stage 1 was the
broad lever.

**Ablation of phase 1** (sink-kept): with the three `land8` landings removed,
phase 1 matches simdjson's stage 1 (citm 265-285k). The landings cost 74k on citm
(20%), 30k on twitter and 18k on random. Each `land8` moves vector data to masks,
does a scalar carry lookahead, moves the result back to a mask and applies a
masked add.

**s104: `land3` (new): three landings with one packed carry lookahead** (land3.h).
- All three landings share the whitespace plane W. The propagate condition "lane
  is all whitespace" depends only on W, so it is computed once.
- Per landing: the generate bit is the carry out of `(X<<1)+W` (one
  `vpternlogq 0xD4` of X<<1, W and the sum), OR the top bit of X, read with
  `vpmovq2m` (port 0, not a port-5 compare).
- The three 8-lane lookaheads are packed into one 64-bit add, in 9-bit groups at
  offsets 0, 9 and 18. Bit 8 of each group receives the carry out and stops it, so
  `C=(A+G+cin)^A^G` resolves all 24 lane carries at once.
- The +1 corrections use one broadcast of C, then per landing a variable shift by
  a lane index vector and `&1`. There is no mask round trip.
- Phase 1 on citm drops from 363k to 331k.

**Result (rel2.sh, 5 interleaved runs, geomean over 22 files): s104 = 0.988x SJ
time** (s87 = 1.029 in the same runs). In other runs s104 measured 0.973, 0.991
and 0.992. It is faster than SJ on 11 of 22 files.
- **Faster than SJ:** apache 0.99, canada 0.97, gmaps-pretty 1.00, gsoc 0.89,
  marine 0.72, mesh 0.68, mesh.pretty 0.86, numbers 0.65, semanticscholar 0.91,
  twitterescaped 0.95, update-center 0.86.
- **Still slower:** citm 1.33, instruments 1.28, repeat 1.31, tree-pretty 1.17,
  twitter 1.17, twitter_api 1.17, random 1.08.

Negative or neutral this round:
- **s103:** vector accumulators for the NEVT/NCONT popcounts. Neutral.
- **s105:** an integer lane (int8l.h, up to 15 digits, 2 gathers, no divide) in
  front of med8. Mixed: the gathers and scatters keep a floor of ~8 cycles per
  number.
- **s106-s108:** a scalar SWAR integer (sint.h: `pshufb` right-align, then
  maddubs/madd/packus/madd). In isolation it measures 11-14 cycles/number on
  citm's integers. Removing its stores makes it slower (22), so the cost is a
  memory-ordering effect, not the arithmetic. The full parser shows no gain.
- **s109:** UTF-8 and escape blocks moved to noinline functions. Slightly worse.
  The ablation gains seen earlier come from the work itself (high-byte masks,
  HB stores), not from register pressure.
- **s110:** classify `min(w,0x7F)` with no `~hib` mask, and detect high bytes once
  per batch with a vector OR. Slightly worse: UTF-heavy files pay to recompute the
  masks.
- **NB:** 32 is worse; 128 is the same as 64.
- **Noise:** separate processes differ by up to ±10% on phase-1 timings. Decide
  only on same-process ratios over several runs.

## Round 12 (s111-s115): number-lane stores, scalar event loop register pressure

**Profile of citm (cycles, same process):** SJ total 930k = stage 1 300k + stage 2
~630k. Ours (s112) = phase 1 340k + events ~730k + numbers ~145k. The event phase is
the gap.
- citm has 85k events: 26.6k quotes, 14.4k numbers, 10.9k `{`/`}`, 10.5k `[`/`]`,
  1.3k null. instruments has 14.8k events (6.9k quotes, 4.9k numbers).
- The standalone scalar loop on dumped GEV/GSC/GPC (stage2probe/evl.c) costs 700k
  on citm. That is 52 instructions per event under cachegrind.
  - The iteration skeleton alone (ctz/blsr plus a byte load) is 170k.
  - Adding the character dispatch makes it 330k.
  - The bodies are the rest.
- The clang asm shows the inner loop spilling SC, PC, the stack base and the
  queue arrays, so it reloads on every event.

**s115: pointer-cursor scalar loop.**
- The tape cursor `T`, stack cursor `S` and pending-string slot `ss` are pointers.
- Blocks are iterated flat; `sb=s+off`.
- The string length is `ctz(rest)-i-1`, with no `off`/`p` terms.
- The standalone loop gets 15% faster on citm. In the parser citm goes from 1.22M
  to 1.115M.
- **rel2.sh R=3: s115 = 0.971x SJ geomean** (s104 0.993 and s112 0.985 in the same
  runs). citm 1.33 → 1.17.
- tcheck, edge, vsuite, gram 1763/0, gfuzz seeds 115/116, u8big, u8bound, u8test
  and surtest are all clean.

Other results this round:
- **s111:** number-lane scatters replaced by `put8` (unpack, then 16-byte stores).
  **s112:** adds vdivpd gated on `hasd&live`. Small gains per number: citm 13.2 →
  12.3 and canada 21.7 → 19.4 cycles/number.
- **Worse:**
  - s113: int8l lane with put8.
  - s114: flat event index again.
  - Computed-goto threaded dispatch (stage2probe/evl2.c): 7-35% slower.
    Indirect branches predict worse than the compare chain here.
  - s115a: force scalar mode. instruments 164k → 186k.
  - s115b: force ev3 mode. citm 1.18M → 1.36M.
  The mode rule stays.

## Round 13 (s116-s122): scalar loop as a noinline function, UTF-8 in bit planes (negative)

**Result: s122 = 0.946x SJ geomean** (rel2.sh R=3; s115 0.954 in the same runs).
- citm 1.15, instruments 1.09.
- tcheck, edge, vsuite, gram, gfuzz seeds 117-119, u8big, u8bound, u8test and
  surtest are all clean. Nesting deeper than the stack still returns 71.

What made s122:
- **s116 (ev3m.h):** ev3's `vpcompress*` to memory replaced with register compress
  plus a plain store. 1-3% on ev3 files.
- **s120:** the pointer-cursor scalar loop moved into `noinline scal()`, so it gets
  its own register allocation. citm -1.5%.
- **s121:** fewer live registers.
  - QR lives at `QP+2*NB`, so one base register serves both queues.
  - A sentinel frame (`st[0]=-1`) replaces the `S==st` underflow compare.
  - citm 1.08M → 1.05M.
- **s122:** close/open tags come from `inc` (1 = `{`, 2 = `[`).
  - A close checks `bad|=cc|(inc^(c>>5))` with no load of the open word.
  - It writes the open word whole.
  - An open no longer stores its tag (the close overwrites it).
  - 1-2%.

Negative this round:
- **s118/s118a-d: UTF-8 validation in the bit-plane domain.**
  - The idea: high bytes get their own class codes and share the stage-1
    transposition.
    - Planes: cont 80-8F/90-9F/A0-BF, leads C2-DF/E0-EF/F0-F4, flags E0|F0 and
      ED|F4.
    - Rule: R = shl1(L2|L3|L4)|shl2(L3|L4)|shl3(L4) must equal cont.
    - Bad bytes are `HB & ~(cont|lead)`.
    - Overlong/surrogate/range need three shifted ANDs.
    - Cross-block shifts use `valignq` + `vpshldq` carried from the previous batch.
    - About 55 ops per batch, against about 100 for the byte-domain check.
  - It is correct (all UTF-8 suites pass) but not faster.
    - Phase-1 only on twitter: 150-155k vs 141-148k.
    - Classification and plane cleanup alone already cost what the old check cost.
    - A per-block `if(hib)` branch for the second lookup is clearly worse; a
      per-batch branch restores ASCII files.
  - Phase 1 is not throughput-bound on ports 0/5 the way the op count suggests.
- **s119: software-pipelined phase 1.** Classify, tile and butterfly batch i+1
  before the logic of batch i. Slightly worse, so per-batch latency is not the
  limit either.
- **s116a: force scalar mode.**
  - Now better on apache (0.90), github (0.92), gmaps (0.94-0.96) and instruments
    (0.99).
  - Worse on twitter_timeline (1.05), update-center (1.06) and random (1.01).
  - NCONT/NEVT does not separate them: instruments 0.163 vs twitter 0.156. Rule
    unchanged.
- **Measured ablations, phase-1 only (SJ stage 1 / ours / no UTF-8 / no landings):**
  - twitter 120k / 160k / 120k / 136k
  - random 131k / 152k (noisy) / 95k / 142-165k
  - citm 310k / 332k / 317k / 283k

## Round 13b (s123): drop the closing-quote landing

**s123 = 0.936x SJ geomean** (rel2.sh R=3; s122 0.948 in the same runs). citm 1.07
(from 1.15) and instruments 1.09.

The change: the third landing (Cl, "every colon is the landing of a closing quote")
is removed, so land3 becomes land2.h. Both stage-2 modes already imply that check,
or get a cheap replacement.
- **Scalar mode needs no replacement.**
  - The `(PC^cc)` parity check forces colon-preceded events to be values (odd
    `cc`) inside objects.
  - `(inc&~cc)` forces object keys (even `cc`) to be strings.
  - So the event before a colon-preceded event is always the string key.
- **ev3 mode:** 2b adds, per 8 events, `vbad |= pc8 & ~((isq<<1)|lastq)`. An event
  with its colon bit set must follow a string event.

Tests:
- tcheck, edge, vsuite, gram, gfuzz seeds 120-122, u8* and surtest are clean.
- A new ev3-mode fuzz with non-string keys (number, literal, array or object as
  key, at random positions across 8-event groups): 0/4000 mismatches.
- s122a (force scalar on s122): only apache gains clearly (0.85); the rest is noise
  or worse.

## Round 13c (s124-s126): where the remaining citm/instruments time is

**Per-file split (min of 3 same-process runs).** Phase 1 = ours phase-1-only (p1_123)
vs SJ stage 1 (sjs1); stage 2 = total minus phase 1.

| file | phase 1, ours/SJ | stage 2, ours/SJ |
|---|---|---|
| citm | 1.01 | 1.09 |
| instruments | 1.04 | 1.08 |
| twitter | 1.16 (UTF-8) | 1.15 |
| twitterescaped | 1.77 (escape validation, which SJ leaves to stage 2) | 0.77 |
| tree-pretty | 1.03 | 1.31 |

**Number ablation (s123x stubs numbatch):**
- citm drops 985k → 873k, below SJ's ~913k. citm's numbers cost ~115k, about
  8 cycles each in the parser; 92% of them are 9-digit integers.
- instruments drops ~150k → 130-142k, about 5 cycles per number.

Results:
- **s124 (negative):** an inline SWAR integer fast path in the scalar loop
  (`x=rd^0x30..`, non-digit mask `((x+0x76..)|x)&0x80..`, 8-digit multiply
  conversion, up to 16 digits, `delim` check).
  - Correct, but citm is no faster.
  - canada gets ~17% slower because floats fall back after the wasted work.
- **s125 (small win):** numbers are tested before true/false/null in the scalar
  dispatch, and an unknown atom fails at once.
  - citm 1-2% faster.
  - rel2 R=3: 0.928x SJ (s123 0.932 in the same runs).
- **s126 (neutral):** branch-free ev3 2a. 2a stays at 35k on instruments.
  - 2a is bound on port 5: three vpcompressb, one vpermi2b and two vpmovzx per
    block.

## Round 14 (s127): numbatch store fix; branch predictability decides the stage-2 mode

**s127:** numbatch's short→med→long handoff no longer uses `vpcompressq` to memory
(now register compress plus a 64-byte store into NB+8 buffers). WIDE mode points
MP/MR at the queue instead of copying it. Neutral to slightly better (canada -2%).

**Forced scalar vs ev3 on s127** (s127a / s127, 3-5 runs):
- **Scalar better:** instruments 0.85, apache 0.82, github 0.89, tree-pretty 0.88,
  twitter_api 0.92/0.93, twitter_timeline 0.94, random 0.95.
- **ev3 better:** update-center 1.10, gsoc 1.15, marine 1.19, mesh 1.08,
  semanticscholar 1.11, twitterescaped 1.03, numbers 1.02, twitter 1.01.
- Every file of 510 KB or less prefers scalar (except numbers, which has no
  containers); every file of 533 KB or more prefers ev3.

**Is that real or a benchmark artifact?** Generated random-structure documents
(stage2probe/gendocs.py) at several sizes, same-process vs SJ:

| doc | auto (ev3) / SJ | scalar / SJ | scalar / ev3 |
|---|---|---|---|
| g30 | 0.87 | 0.86 | 0.99 |
| g100 | 0.49 | 0.93 | 1.90 |
| g250 | 0.58 | 0.97 | 1.67 |
| g500 | 0.61 | 0.97 | 1.59 |
| g1000 | 0.67 | 1.02 | 1.53 |
| g4000 | 0.68 | 1.03 | 1.52 |

Container-heavy random documents (c*, NCONT/NEVT 0.61, so auto picks scalar):

| doc | scalar (auto) / SJ | forced ev3 / SJ |
|---|---|---|
| c30 | 0.67 | 0.87 |
| c250 | 0.84 | 0.78 |
| c1000 | 0.84 | 0.78 |
| c4000 | 0.82-0.84 | 0.77 |

What this shows:
- On documents the branch predictor cannot learn, the branch-light ev3 writer is
  1.5-2x faster than SJ. Branchy code (SJ's stage 2 and our scalar loop) only
  looks good on small documents parsed over and over, where the predictor learns
  the document itself (30 KB: scalar ≈ ev3 even on random structure).
- A size rule (scalar if L ≤ 512 KB) would fit the corpus, but it would exploit
  that repeat-parse effect. It is not adopted.
- A deterministic predictability proxy (predproxy.py: a history-4 class predictor's
  miss rate) separates random documents (0.60-0.76) from real files (≤0.39). It
  does not rank the real files by which mode wins (instruments 0.24 → scalar,
  update-center 0.24 → ev3), so it is not used either.
- The mode rule stays `3*NCONT >= NEVT`.
- **s128 (negative): fused ev3 2a+2b.** 2b runs each group of 8 as soon as 2a has
  the positions and closing quotes, hoping to overlap 2a's port-5-bound compress
  work with 2b. It is 12-15% slower (instruments 157k → 177k, twitter, apache).
- **numbatch microbench (cycles per number, s127):** citm 12.6, instruments 6.2,
  twitter 15.4.
  - citm's 9-digit integers go through med8: 3 gathers (~13 cycles per 8) plus
    ~80 vector ops.
  - In 2a, the three `vpcompressb` per block (~2.9 cycles each) account for nearly
    all of its 35k on instruments.

**Standing result (rel2.sh R=5, same-process, geomean over 22 files): s127 = 0.922x
SJ time** (s104 0.976 in the same runs).

| file | s104 | s127 |
|---|---|---|
| citm | 1.346 | 1.053 |
| instruments | 1.138 | 1.051 |
| twitter | 1.161 | 1.175 |
| tree-pretty | 1.196 | 1.161 |
| repeat | 1.247 | 1.092 |
| twitter_api | 1.156 | 1.148 |

## Round 15 (s129): integer-only lane over staged 16-byte windows

- When the scalar loop queues a number, it copies the number's first 16 bytes
  into a staging buffer (QWS).
- int8s loads 8 staged numbers with two `vpermt2q`, with no gathers. It parses
  integers of up to 16 digits that end at a delimiter:
  - non-digit mask, then `tz8z` for the length;
  - a terminator bit test and a leading-zero test;
  - right-align (`shldv`/`sllv`), then maddubs/madd/mul_epu32 to get the value.
- Anything else goes to the old numbatch. If more than half of a batch fails, the
  int lane is skipped for the next 16 batches.

Results (3 same-process runs):
- citm 956-1113k → 882-893k, against SJ 917-989k. **citm is now below SJ (~0.96).**
- canada +2-3%.
- edge, vsuite, gram, u8test and gfuzz 127/128 are clean, as are hand cases
  (leading zero, 16/17 digits, `-0`, `1.5`, `1e3`, `123x`).

## Round 16 (s130-s134): instruments below simdjson

- s130 (ev3i.h): inline gather-based short-int lane inside ev3 2b. Correct but
  +7% on instruments (gathers are about 4.2 cycles each and run on p0/p5). Negative.
- **s131 (ev3j.h): winner.** `numbatch_int` takes a `staged` flag. The scalar
  path stages the 16-byte windows when it queues a number (staged=1). The ev3
  path stages all NB windows in one tight loop just before the int lane
  (staged=0). This lets the integer-only lane also run on ev3-mode documents.
  Instruments goes from ev3 + the old numbatch to the vpermt2q int lane.
- s132 (ev3k.h): a rank table replaces compress/expand in 2b. No gain.
- s133 (ev3l.h): branchless isn/isc compaction plus a literal list. 2b got slower. Negative.
- s134 (ev3n64.h): EP3/CQ3 stored as u64, so 2b loads them without cvt. Instruments
  is level with s131, but canada and the geomean are worse, so it was not adopted.

R=5 same-process rel2 (ratio of time vs simdjson; lower is better; full
table in rel2_s131_s134.txt):

| lib  | geomean | instruments | citm  | twitter |
|------|---------|-------------|-------|---------|
| s129 | 0.891   | 0.924       | 0.954 | 1.138   |
| s131 | 0.880   | 0.880       | 0.956 | 1.103   |
| s134 | 0.895   | 0.886       | 0.958 | 1.121   |

**Instruments and citm are both below simdjson with s131.** Remaining above
1.0: twitter*, random, repeat (strings and escapes dominate).

s131 passed the full correctness suite: edge 0, vsuite clean, gram 1763/0,
u8test, u8big and u8bound 0, surtest 0, gfuzz seeds 131-133 0/20000 each, and
tcheck on bench, the simdjson examples and gen with 0 failures.
