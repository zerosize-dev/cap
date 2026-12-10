# core2 - round 2 core/number/whitespace work

Deliverable: `cap_core2.rls` (drop-in for `src/cap.rls`, same exports/ABI; `rul check --shared` OK).
Generator: `python3 gen_core2.py OUT.rls [opt=val ...]` (input `base0.rls` = pristine pre-round-1 base, helper `rb.py`).
Tools: `mk.sh NAME [opts]`, `run.sh` (rbench), `ir.sh` (callgrind Ir/B), `fn.py`, `hot.py`, `chk.sh`, `cmp.c`, `cmpmany.c`.
Baseline = current `src/cap.rls` (= round-1 `core/cap_core.rls`), built as `out/base`.

## Results (rbench GB/s, 3 alternating runs, noise ~5%; callgrind Ir/byte)
| file | base GB/s | core2 GB/s | base Ir/B | core2 Ir/B |
|---|---|---|---|---|
| twitter | 1.07-1.33 | 1.28-1.34 | 13.37 | 12.98 |
| citm_catalog | 1.11-1.17 | 1.86-1.87 | 19.71 | 9.75 |
| canada | 0.47 | 0.68-0.69 | 44.37 | 29.83 |
| github_events | 1.45-1.52 | 1.49-1.54 | 15.75 | 15.40 |
| gsoc-2018 | 2.33-2.42 | 2.43-2.49 | 6.78 | 6.72 |
| apache_builds | 1.23-1.26 | 1.26 | 16.02 | 15.86 |
| update-center | 1.33-1.37 | 1.33-1.35 | 12.27 | 12.26 |
| mesh | 0.45-0.46 | 0.57 | 49.74 | 37.44 |
| marine_ik | 0.44-0.46 | 0.58-0.59 | 45.24 | 32.43 |
| numbers | 0.56 | 0.66 | 41.40 | 33.11 |
| mesh.pretty | 0.526 | 0.710 | 31.5 | 24.6 |
| tree-pretty | 0.959 | 1.039 | - | 22.9 |
Machine: IPC ~5, so time tracks instruction count; Ir/B is the primary A/B metric.

## Changes (all in the generator)
1. Whitespace (func 9 skip_ws, inline in parse): unroll wsw 3->5 words; per-word cheap test `w^0x2020..!=0` before find-first (wsx);
   `wsnl`: newline/CR/tab entry bytes handled and space skipping restarted after them (newline+indent pattern), nested-if entry test so common
   path is 1 compare for `\n`... and 2 for space. citm 19.7->~12 Ir/B from this; mesh.pretty 31.5->24.6. A 3-compare entry test (w1) cost +0.4 Ir/B on citm/apache: rejected.
2. New func 11 number scanner, loop-free: shared-shift unaligned windows from 4 aligned words; dot removed from digit stream by byte merge;
   arms: ints <=7 digits, decimals (int part <=7, <=19 total digits, 3 sub-arms), ints 8..15 digits; rest -> slow func 8.
   Exponent deferred: num stops before e/E and parse (cold path in AL) re-parses the number via func 8 (`edef`). Return packs term byte in bits 32+ (`cn`),
   so the main loop does not reload the next byte.
3. Conversion: Clinger exact for w<2^53; new double-double path for w<10^18 (accepts only if fma rounding probes agree, else falls to Eisel-Lemire);
   exact leading-zero count (`nzl`); live-range shortening (`late`). dd: -10% Ir on canada, ~+4% time (f64 cast/cvt are multi-uop); neutral on mesh. Kept.
4. Main loop: `cn` (producers set `c`), value dispatch refactor.

## Negative results / not adopted
- Ints inline in the main loop (ints=1/2): +8-10% slower on float-heavy files before func 11; no gain on citm after it. OFF.
- BrTable on ConstDataLoad class table (bt=1): identical Ir, but citm 1.86->1.73, canada 0.66->0.63 (indirect-branch mispredicts). OFF.
- leaf11 (num with no Call, slow path via func 8 from parse): no Ir gain, marine_ik slower. OFF.
- RegionIndexInBounds proofs for byte_at: impossible, input regions have min_len 0 (verifier). 
- wsw / unroll sweeps beyond chosen values: within noise.
- Not done: 4-byte UTF-8 (utf8_run is ~13% of twitter Ir, CJK ~46 instr/6B), per-token micro ideas (next byte from word, superinstructions) judged no gain.
  The string-scan classify is at its floor (12 ops/word).

## Correctness
`chk.sh final`: result code + tape words identical to base on 25491 files (16276 valid, 9215 error cases): bench/data(+small), jsontestsuite,
fuzz1-3, big adversarial, random number corpora (flat/pair/obj/clean/mid, 294k near-halfway `hard*`), tiny docs, 600 whitespace-fuzz docs (incl. illegal control bytes): mismatches=0.
`cmpmany` on 565,716 short docs over alphabet `019-+.eE ` (98,573 valid, 467,143 errors): 0 mismatches.
Mutation tests: wrong lowm / wrong k2 bound detected by chk/cmpmany. dd acceptance forced true (bug=1) NOT detected: its guard only
matters for inputs unreachable from decimal strings; correctness there rests on the analytical error bound (documented in generator comments). Weakness acknowledged.
