# par3: cap_parse_par rebuilt on the current src/cap.rls core (core3 + layout-predicted number parsing)

Deliverables: `cap_par3.rls` (best; = `python3 mkpar3.py cap_par3.rls`), generators `mkpar3.py` (assembly + worker/stitch/entry code),
`gen_core3f.py` (gen_core3 with a `frag=True` fragment-parser mode), `gen_shapes3.py` (gen_shapes with a movable predictor slot, `make(opt)` returns
the whole cap module text), lib `out/libfin3.so` (production), `out/libfint3.so` (tiny thresholds, for tests), `out/base/libbase.so` (= current src/cap.rls, the oracle).
Build: `python3 mkpar3.py out/X.rls [opt=val]; ../tools/build.sh out X out/X.rls`.  Tools: `rbpar` (bench, `T=N` prof timeline with `prof=1` builds),
`il.sh` / `il3.sh` (interleaved vs simdjson `sjb`), `ab.sh` (A/B of libs), `bal.sh`/`patt.sh`/`tl.sh` (timeline helpers), `cmppar`/`cmppar_x`/`rep`/`cmp`/`cmpmany`
(correctness), `runtests3.sh`+`runtests3b.sh`+`runx.sh`+`chk3.sh` (suite; logs `tests_part1.log`, `tests_part2.log`), `fragbench` (seq vs fragment-parser speed).

## What was done
1. **Sequential path and fragment parser are the current core.**  Base module = `gen_shapes3.make()` = src/cap.rls regenerated (verified identical to
   src/cap.rls except the predictor slot, below).  Func 17 (fragment parser) = `gen_core3f.build(opt, frag=True, fid=17)`: the core3 loop with the
   par2 fragment hooks ported by hand (virtual frames, `stop` check at commas, `finish()` header, unknown-kind virtual frame handler, `dlim`, first-token comma),
   and it calls the same func 11 (layout-specialised `num_fast`, ~100 generated layouts) / func 10 / func 4 as cap_parse.
   Single-thread speed of the fragment parser vs cap_parse (`fragbench`, whole doc, GB/s): canada 0.827 vs 0.851, marine_ik 0.575 vs 0.574, mesh 0.571 vs 0.578
   (so the stop/dlim hooks cost 0-3%).
2. **Predictor state per worker, slot check.**  The shapes predictor uses 3 stack words (candidate list, parked list, hold counter).  In src/cap.rls they are stack[1024..1026],
   which collides with the fragment parser (frames 959..1090: virtual frames V_j at 1024-j, SENT 959, real frames 1024..1087; finish() header 1100..1102; meta block 1104..1440 per worker;
   prof timeline 1897..2000; debug 2040/2041).  Moved the predictor to **stack[1600..1602]** in BOTH func 12 and func 11 (`PRED` in gen_shapes3/gen_core3f; func 11 is shared, callee id < caller id forbids two copies).
   cap_parse of the par3 module is therefore src/cap.rls with 3 constants changed (checked bit-identical on 25.7k files, below).  Each worker (and main for fragment 0) initialises the predictor at fragment entry (`_K` stores, as func 12 does after its capacity check).
   Predictor state is only a speed hint; all layout checks are conservative, so fragments starting mid-array are exact (confirmed by the sweeps).
3. **Patch loop** (func 20: adds the base delta to START/END payloads of every container record of a fragment, on every worker's critical path): unrolled x16 branchy (`pun=16`).
   Patch time canada 84 -> 40 us, marine_ik 116-150 -> 60-68 us per worker (x1 / x4 / x4 branchless / x8 / x16 / x32 measured: branchless slower, x16 best).
4. **Cost model re-fit for the faster core** (`calib.py`, `fit*.py`, `model.py`, `bal.sh`).  Sequential single-core micro-measurements (synthetic int / decimal / string docs + corpus,
   `fit2-4.py`) show cost is per token, not per byte: ~10.7 ns per comma-separated value, ~11 ns more per decimal (dot), ~10.7 ns per newline, digits ~0.
   Whole-chunk parallel timings (`calib.py`, 24 random splits x 5 files) fit slightly higher (comma 215, dot 232, newline 152 units, 1 unit = 1/16 ns) and are noisy (per-chunk error 9-16% even on the uniform canada: thread timing noise, not model error).
   New defaults `cws=14 cdig=0 cq=32 ccom=172 cdot=183 ovh=100` (new feature: dot count, `cdot`; also available `cnl` newline, `ccol` colon; tried, not better in end-to-end A/B).  The old weights (19/22/52/156, ovh 60) over-predicted digit-dense
   integer regions (marine_ik tail: face-index arrays) and under-predicted short decimals: marine_ik worker parse-end skew was ~300 us (main 1601, w1 1637, w2 1779, w3 1476), now ~100 (1570/1668/1614/1640).
   End to end A/B (9 rounds, ab.sh): marine_ik 2236 -> 2171 us, mesh 899 -> 858 us, canada unchanged.  ovh 140, beta 3/8, sshift 12/13, K=3 for marine/canada, K=4 for mesh, thp 0/1, tape populate: all worse or noise (see below).

## Result (GB/s, interleaved: one sjb run then one cap_parse_par run, 1 s each; il.sh, idle window right after a VM restart, 8 rounds)
canada (par3 1.71-1.79 except 2 rounds, vs sjb 1.38-1.49)
| round | sjb | par3 |
|---|---|---|
| 1 | 1.445 | 1.769 |
| 2 | 1.417 | 1.767 |
| 3 | 1.483 | 1.769 |
| 4 | 1.486 | 1.776 |
| 5 | 1.380 | 1.793 |
| 6 | 1.475 | 1.776 |
| 7 | 1.413 | 1.714 |
| 8 | 1.413 | 1.717 |

marine_ik (sjb 1.36-1.50; the first 3 rounds are par3 wins, then the machine got slower for the multi-threaded run only)
| round | sjb | par3 |
|---|---|---|
| 1 | 1.444 | 1.486 |
| 2 | 1.455 | 1.512 |
| 3 | 1.490 | 1.543 |
| 4 | 1.361 | 1.360 |
| 5 | 1.499 | 1.296 |
| 6 | 1.495 | 1.390 |
| 7 | 1.475 | 1.395 |
| 8 | 1.485 | 1.405 |

mesh
| round | sjb | par3 |
|---|---|---|
| 1 | 1.428 | 0.840 |
| 2 | 1.403 | 0.874 |
| 3 | 1.385 | 0.840 |
| 4 | 1.408 | 0.788 |
| 5 | 1.423 | 0.812 |
| 6 | 1.413 | 0.794 |
| 7 | 1.428 | 0.777 |
| 8 | 1.386 | 0.791 |

Second window (il3.sh: sjb, par3, par2 per round, 6 rounds): canada par3 1.46-1.72 / par2 1.37-1.56 / sjb 1.42-1.47; marine_ik par3 1.35-1.55 / par2 1.31-1.50 / sjb 1.35-1.48;
mesh par3 0.82-0.96 / par2 0.74-0.89 / sjb 1.30-1.42.  par3 is +5..10% over par2 on every file at the same instant.
Later windows were noisy for the multi-threaded runs only (host steal: canada par3 0.98-1.63 while sjb stayed 1.27-1.37; raw output `final_il.txt` is the last such window, kept for honesty): any claim below 5% needs an idle VM.

## Fixed-cost anatomy (prof timelines, us from entry; canada / marine_ik / mesh(K=3))
spawn 3 workers 74-94 (mesh 45), sampling+bounds 25-47, go 106-143 (mesh 77); worker copy-in (madvise-populate src window + memcpy) 100-160 after go;
parse; then per worker: export -> src drop (~90: munmap of ~190 populated pages + shootdown IPIs, it overlaps the base wait but is the binding term) -> patch 40-68 -> copy-out 40-110 -> drop tape/stack ~50 -> exit;
main join of the 3 threads 90-170 after the last copy-out (glibc `madvise(DONTNEED)` of the 8 MB thread stack + futex wake latency).  Channel sends are futex-wake syscalls.
canada: parse ends ~930-990, end ~1330-1400; marine_ik: parse ends ~1600-1680, end ~2100-2200; mesh: parse ends ~560-650, end ~870-910.  Post-parse tail is 400-500 us everywhere, pre-parse 100-300 us: about 40% of canada/marine and 60% of mesh wall time is fixed cost.
mesh cannot approach simdjson (0.55 ms) with ~400 us of fixed overhead plus single-core 0.58 GB/s.

## Negative / neutral results (all A/B interleaved, 7-9 rounds, medians)
- Late src drop (after copy-out) for all workers (`lsd=1`) or only the last worker (`lsd=3`): canada +4.6% / +2.4% slower, marine +2.6% / +2.2% slower.  Same total work, moved.
- No explicit drops, let TaskJoin reclaim (`nodrop=1`): +4% canada, +2% marine slower.  Final per-worker "I'm done" message and main spins before TaskJoin (`fin=1`): no change (the cost is thread teardown, not wake-up).
- Patch unroll branchless (`pbl=1`): slower than branchy.  Patch list instead of tape scan: not built (canada has 50% container records, so no gain expected).
- Cost-model variants: ovh 140, beta 3/8, sshift 12/13: within noise or worse (mesh +5%).  Extra features (newline, colon) fit sequential data well but did not improve end-to-end balance.  Fit per-chunk noise is ~9% even for a uniform file, so the model cannot go below ~5% skew.
- K=3 for 2.2-3 MB files: canada +10%, marine +22% slower (K=2: +35% / +66%).  K=4 for mesh (thr4=600K): +5% slower; K=2: +13% slower.  thp=0 / thp=1 / tape populate: +6..+40% slower.
- Spawn tree and src+bounds overlap estimated at <=30 us each (1.5%): not built.  Region sharing between tasks is not possible in Rul (workers may not touch Input/Output regions).

## Correctness (reference = out/base/libbase.so = cap_parse of current src/cap.rls; tape + status + result bit-identical required)
Part 1 `tests_part1.log` (full suite, libfin3 production / libfint3 = thr2=300 thr3=600 thr4=1200 sshift=5 mg=16 so dynamic bounds run on tiny docs), part 2 `tests_part2.log`, exhaustive `runx.sh`:
- all bench data + big docs + core big (production lib): 34 files, 0 mismatches (par 10, fallback 11, seq 13: same routing as par2).
- tiny-threshold lib on jsontestsuite + small + fuzz1/2/3 + bench + rnd + gen a/b: 26244 runs, 0.
- forced-chunk sweeps (-s): jsontestsuite+small 4326 runs; fuzz1 4864 files 256,621 runs; production `-s -t4999` on bench 4842 runs; all 0.
- **finished par2's partial sweeps** (with larger strides to fit time): fuzz2 `-s -t23` 6000 files 250,335 runs, gen docs a `-s -t37` 4500 files 521,257 runs; 0.
- number-layout docs through the par path: gen_layout_tests.py (116 layout families x 30k numbers, ~0.5 MB each, seeds 1 and 2) and gen_mixed.py (same numbers as pairs `[[a,b]..]`,
  object lists, pretty arrays, nested coordinate arrays; seeds 1 and 2): default policy 4x116 files, forced-chunk sweeps `-s -t1999` 4 x ~25k runs (100k runs) + `-s` 46,400 runs, low-threshold lib 232 files: 0 mismatches
  (numbers of every layout land on chunk boundaries: chunk sizes cs = 1..len at stride).
- small layout docs (cnt=250, seed 3): `-s` 45,240 runs; **exhaustive** (every forced chunk size 1..len, cnt=60 docs of both kinds, seed 4) 232 files **255,088 runs**: 0 mismatches.
- cap_parse (func 12 with the moved predictor) of the par3 module vs src/cap.rls: `chk3.sh` 25,723 files (bench, small, jsontestsuite, fuzz, big, rnd, layout docs) 0 mismatches;
  cmpmany on the per-layout terminator-variant docs (`, ] e5 E-3 .5 .. x` at buffer end) 188,924 docs 0.
- repeated runs for races (default policy, 4 threads): rep x2000 on canada, marine_ik, mesh, mesh.pretty = 8000 runs, 0 mismatches, 0 non-par; tiny-threshold lib x300 on 6 files = 1800 runs; layout docs x400 on 4 files = 1600 runs; all 0.
Total runs this session > 1.4 M, 0 mismatches.  Abort path (spawn failure, `nosp=N`) was not touched; not re-run.

## Verdict
canada: clear win, +15..25% over simdjson in idle windows (par3 1.71-1.79 vs 1.38-1.49 GB/s; par2 was +3-6%); margin shrinks to 0..+10% when the host steals vCPUs.
marine_ik: tie.  Idle window: wins the first 3 rounds by 3-5%, loses the rest by 6-12%; per-round 0.87-1.06x, median about 0.95x.  Not flipped robustly: the +10% needed would take ~200 us off 2.1 ms and every remaining
candidate (thread start/teardown, src munmap, join latency) is OS/runtime cost that A/B shows cannot be moved (only cut by the Rul runtime or a persistent worker pool, which a stateless C-ABI function cannot own).
mesh: 0.78-0.87 GB/s vs 1.4 (0.6x), +5-10% over par2 only; fixed cost (~400 us) is 45% of its wall time, so it cannot win in this design.
Net: the port gives +9-10% on canada and +3-5% on marine_ik/mesh over par2 (single-core speed + balance + patch); a marine_ik win needs a lower-overhead runtime path, not more tuning.

## Density gate (adopted into src/cap_par.rls)
Integration benchmark showed the default policy *losing* 2-3x vs sequential on string-dense docs (twitter, twitterescaped, update-center, gsoc, semanticscholar):
their chunks mis-speculate string state, which stitch only detects after every worker finished, then the sequential parser runs again.
Fix (`gate2=1`, default): func 28 (sampler) now also sums quotes and numeric separators (`,` + `.`) of the sampled words and runs *before* spawning;
parallel only if `numeric > 2*quotes` and `numeric > 0.3 per sampled word`, else plain cap::parse (stack[2041] = -50).
Bench-corpus routing: parallel = canada, marine_ik, mesh, mesh.pretty; sequential = everything else; zero abandoned attempts (was 5 of 11 big files).
Forced chunk sizes (cs>0) bypass the gate, so the sweeps still exercise the parallel path.
