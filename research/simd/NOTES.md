# research/simd: two-stage / fused designs on the vendored compiler's byte-SIMD ops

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
