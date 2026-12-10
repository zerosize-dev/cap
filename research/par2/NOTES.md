# par2: improved multicore cap_parse_par

Source: `mkpar.py` (generator, default options = production), best output `cap_par2.rls`
(identical to `out/fin2.rls`). Build: `python3 mkpar.py out/X.rls [opt=val]; ../tools/build.sh out X out/X.rls`.
Tools: `rbpar` (bench, `T=N` timeline), `cmppar` (equivalence vs cap_parse, `-s` forced-chunk sweep),
`rep` (repeat runs), `il.sh` / `ab.sh` (interleaved vs sjb / A-B), `runtests.sh`, `tests.log`.

## Final result (interleaved with sjb, same window, idle VM, K=4, GB/s; ms in parens)
| file | simdjson | orig par | par2 |
|---|---|---|---|
| canada | 1.45 (1.47ms) | 1.15-1.23 (1.83-1.96) | 1.56-1.60 (1.41-1.45) ; one 1.33 outlier |
| marine_ik | 1.41-1.49 | 0.97-1.01 (2.95-3.07) | 1.38-1.48 (2.02-2.17) |
| mesh (723KB) | 1.37-1.40 | 0.71-0.75 (~1.0) | 0.76-0.83 (0.88-0.95) |
| big_nums 16MB | 0.63 | - | 1.05 |
| big_obj 10.7MB | 1.18 | - | 1.66 |
Noise is about +-3%, with occasional spikes.

## Changes (what each bought)
1. Gate handshake (gate=2): workers RegionNew, report ready, spin for go; main spawns all, picks bounds, then
   releases. Reason: madvise populate held mmap_lock (read) and blocked main's spawn mmaps; spawn 225us -> ~62-75us.
2. Incremental stitch: main stitches each fragment as its export arrives, releases that worker at once (base),
   waits only for released workers. Overlaps stitch with other workers' parse.
3. Source drop after export send (was before, on critical path).
4. THP (2MB madvise) on tape region only, no populate: cheaper fault/unmap. THP on src+tape was worse.
5. Dynamic chunk boundaries: sample 1 word per 2KB, SWAR count of ws/digit/quote/comma bytes, cost model
   (regressed from measured chunk times), binary-search equal predicted finish incl. main's head start and
   worker overhead. Static weights alone gave ~6%; this is the largest single gain on marine_ik (3.0 -> 2.1ms).
6. Prescan hardening: boundary inside a short key string found no comma -> -121 fallback (7ms); retry with ins=1.
7. Spawn-failure abort path (tested with nosp=N): go=-1/base=-1 to spawned workers, join, sequential parse. No hang.

## Cost breakdown (canada, K=4, orig -> par2)
spawn 225 -> ~70us; copy-in 200-330 -> ~100us; parse ~850 -> ~950-1060 end (balanced); stitch+patch+move ~160 -> tail
~60 stitch + 60-110 patch + 50-90 memmove; exit/teardown 100-250 -> 60-100 (munmap IPIs); join ~130 -> ~100.
Floor: per-core parse ~0.7 GB/s so 4 cores ~0.9ms ideal; page populate/unmap ~1us/page, unmap IPIs ~20-28us each.

## Negative / not done
hand (hand all regions to main), hs (src only), pj (pipelined join), dn (DONTNEED before drop): no gain or worse (hs ~80us worse).
Tape populate vs touch: noise. THP on src: worse. Spawn tree: unnecessary once uncontended (~20us/spawn).
Core3 rebase: +1.3% canada only, not done. Lower K thresholds (256K/512K/1M kept): worse on mesh/numbers/instruments.

## Correctness (tests.log; reference = cap_parse tape bit-identical)
- All bench data + big docs + core big: 34 files, 0 mismatches (par 10, fallback 11, seq 13).
- libfint2 (thresholds lowered so dyn bounds run on tiny docs): jsontestsuite+small+fuzz1/2/3+bench+rnd+gen docs:
  26244 runs, 0 mismatches. Forced-chunk sweep (-s): jsontestsuite 4326 runs 0; fuzz1 4864 files 256624 runs 0.
- Production lib `-s -t4999` over 22 bench files: 4840 runs, 0 mismatches.
- rep x2000 x4 files (canada, marine_ik, mesh, mesh.pretty): 8000 runs, 0 mismatches, 0 non-par fallbacks;
  rep x300 x6 files with libfint2: 1800 runs, 0 mismatches. nosp1-3 abort tests: correct, no hang.
- Not completed (killed, too slow): fuzz2 -t3 and gen_docs -t7 sweeps. Coverage there is partial (default-knob runs completed).

## Verdict
canada: beats simdjson by ~7-10% (1.41-1.45 vs 1.47ms), thin and VM-noise sensitive. marine_ik: tie to ~5% slower
(was 45% slower). mesh and other small/string-heavy files (citm, twitter, gsoc, update-center, random) still lose or
fall back to sequential. 10MB+ docs win clearly.
