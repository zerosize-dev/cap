# Can stock Rul 1.2 beat simdjson? A lower bound from measured costs

All figures measured on this VM (Ice Lake Xeon 2.3 GHz, 4 vCPU); sources in the track NOTES.md.

## Single core, string/structure-heavy files (twitter.json)
- simdjson: 617 KB in ~127 us (4.86-4.96 GB/s).  cap's tape for this file has ~29.6k records
  (one per ~21 input bytes) -> simdjson's budget is ~4.3 ns = ~10 cycles per record, all-in.
- Rul x86 emitter: ~2.5-3.3 x86 instructions per Rul node, mostly spills; every 64-bit constant
  re-materialised with movabs at each use; ~10 usable GPRs (numbers/, swar/).
- Writing one tape record (2 RegionStore + tag compose + index bump) is ~6 nodes ~ 18 instrs
  ~ >= 5 cycles.  Scanning its ~21 bytes at the fastest Rul scan measured anywhere (quote-only
  SWAR, 7.1 GB/s, columns/) is ~3 ns ~ 7 cycles.
- => >= 12 cycles/record before dispatch, validation or UTF-8 checks, vs simdjson's ~10.
  No algorithm closes this; it is a property of the emitter and of the ISA (no byte vectors:
  columns/ shows f64x4 kernels lose to scalar SWAR for byte classification).

## Multicore (parallel/)
- Fixed cost per parallel call >= ~0.3 ms (ABI call + per-call stack mmap, ~38 us per worker
  spawn, copy-in because workers cannot read caller buffers, first-touch faults).  4 vCPU scale
  2.0-2.35x.  This alone exceeds simdjson's whole parse on twitter / github_events (~0.13 ms) and
  nearly equals citm (~0.38 ms).
- Break-even per-core speed for large number-heavy files: canada ~0.72 GB/s, marine_ik ~0.70,
  mesh ~0.9 (cap today 0.46 / 0.42 / 0.40; numbers/ estimates a single-core ceiling 0.5-0.7).

## Conclusion
Stock Rul 1.2 cannot beat simdjson on string/structure-heavy JSON, single- or multi-core.  A win
is arithmetically possible only on large number-heavy files, with a separate TASK|DIVERGE(|FFI
memcpy) export and ~1.6x single-core gains (pending research/core/).  Across-the-board parity
requires Rul ISA/emitter changes (byte vectors with bitmask results, or a non-spilling emitter).
