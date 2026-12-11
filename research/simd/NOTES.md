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
