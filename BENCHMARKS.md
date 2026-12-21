# Benchmarks: verified Rattle JSON parser vs simd-json

## Result

All Rattle numbers come from the **proved** build. Rattle runs `asm fn` machine code only when its proof
checks, so the two AVX-512 kernels measured here (`classify` and `flatten16`) are the verified ones.

Median of 25 rounds, simd-json tape and Rattle taking turns (`bench/interleave.py`; the schema row from
15 rounds the same way). "Paired" is the median of the per-round ratios, which is the least sensitive
to the host's slow spells; the last column also gives the change by the median and by each side's best
round. Cycles are TSC cycles (2.10 GHz) per input byte, from the medians.

| Dataset | simd-json tape | **Rattle tape** | cycles/byte (simd-json / Rattle) | Rattle vs simd-json tape: **paired** (median / best) |
|---|---:|---:|---:|---:|
| twitter.json (631 KB) | 1.736 GB/s | **2.182 GB/s** | 1.21 / 0.96 | **+24.9%** (+25.7% / +34.1%) |
| canada.json (2.25 MB) | 0.699 GB/s | **0.874 GB/s** | 3.00 / 2.40 | **+22.8%** (+25.0% / +1.8%) |
| citm_catalog.json (1.73 MB) | 1.851 GB/s | **2.387 GB/s** | 1.13 / 0.88 | **+29.9%** (+29.0% / +32.8%) |
| logs.ndjson (100 MB), general parser | 0.765 GB/s | **0.785 GB/s** | 2.75 / 2.68 | **+3.8%** (+2.6% / +6.2%) |
| logs.ndjson (100 MB), schema fast path | 0.741 GB/s | **1.637 GB/s** | 2.83 / 1.28 | **+124.3%** (+120.9% / +117.7%) |

Rattle is ahead of simd-json's tape API on all four datasets, including NDJSON through the general
parser, and canada.json, which is almost all floats. It is ahead of simd-json's DOM API on all four by
2–4× (full table below).

Notes on the table:

- **The VM moved to a different host before this run.** It is now an Intel Xeon at 2.10 GHz (Emerald
  Rapids, with AVX-512 FP16/BF16); the earlier figures in this file came from a 2.30 GHz Xeon. simd-json
  was rebuilt from clean on the new host with `-C target-cpu=native`. Compare ratios across hosts and
  days, not absolute speeds.
- **NDJSON's margin shrank on this host.** On the old host the general parser led by 13%; here the same
  build before the latest change also leads by only about 3%. Lines are at most 206 bytes, so the
  `flatten16` change below never runs on them; the difference is the host.
- **canada's best-round column is not meaningful here.** One simd-json round hit 0.900 GB/s against a
  median of 0.699; the paired and median figures agree with each other.
- **The schema fast path is specific to these logs.** It doubles NDJSON speed. The general-parser row
  shows the gain without it.
- **The host is noisy.** The VM sometimes slows down for tens of seconds, which can cost a parser a
  third of its speed for a round. Taking turns spreads those spells over both parsers. A run of
  `bench/run_bench.py`, which runs each parser's rounds back to back, can put a whole spell on one side.

## Full table

From `bench/run_bench.py --rounds 7` (`bench/results.md`, `bench/results.json`), on the new host with
the same build as the table above. This includes the DOM API. Each parser's rounds ran back to back, so
the table above is the better comparison of the tape APIs; the two agree within a few percent here.

| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.695 | 3.02 | -63.0% | +0.0% |
| twitter.json | simd-json tape | 1.877 | 1.12 | +0.0% | +170.1% |
| twitter.json | Rattle tape | 2.370 | 0.89 | +26.3% | +241.0% |
| canada.json | simd-json DOM | 0.288 | 7.29 | -60.1% | +0.0% |
| canada.json | simd-json tape | 0.722 | 2.91 | +0.0% | +150.7% |
| canada.json | Rattle tape | 0.888 | 2.36 | +23.0% | +208.3% |
| citm_catalog.json | simd-json DOM | 0.613 | 3.43 | -68.9% | +0.0% |
| citm_catalog.json | simd-json tape | 1.971 | 1.07 | +0.0% | +221.5% |
| citm_catalog.json | Rattle tape | 2.436 | 0.86 | +23.6% | +297.4% |
| logs.ndjson (100 MB) | simd-json DOM | 0.384 | 5.47 | -49.5% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.761 | 2.76 | +0.0% | +98.2% |
| logs.ndjson (100 MB) | Rattle tape | 0.801 | 2.62 | +5.3% | +108.6% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.665 | 1.26 | +118.8% | +333.6% |

## Stage 1 alone

`json_cli stage1 FILE 300` runs only the structural index: classification, string/escape masks, UTF-8
validation and the index of positions. Median of 7 rounds, the build before `flatten16` and the build that
added it taking turns (old host):

| Dataset | Before `flatten16` | With `flatten16` | Gain |
|---|---:|---:|---:|
| twitter.json | 4.07 GB/s | 4.29 GB/s | +5.6% |
| canada.json | 4.45 GB/s | 5.16 GB/s | +16.0% |
| citm_catalog.json | 5.47 GB/s | 5.51 GB/s | +0.8% |

This **misses the plan's target of 8 GB/s for stage 1 on twitter**. Before the AVX-512 kernels, stage 1
ran at 3.07 / 3.23 / 3.52 GB/s. Two hand-written kernels now do most of the vector work:

- `classify` makes the six byte-class masks of 16 blocks. It added 32–50%.
- `flatten16` writes the positions of the structural bits of 16 blocks. It uses `vpcompressb` of the
  bytes 0 to 63 by each mark, then widens them to 32 bits and adds the block's base. It replaced a scalar
  `tzcnt`/`blsr` loop. Its gain is largest where structurals are dense, as in canada.
  A block with at most 16 structurals, the usual case, now gets one widen and one 64-byte store; only
  denser blocks get all 64 entries. The proof covers both paths: entries past a block's count are
  filled with the block's base, up to 16 or 64 (`width` in `specs/Lib.antt`). Against the version that
  always stored 64 entries, stage 1 alone gained +15.5% on twitter, +20.4% on canada and +28.6% on
  citm (median of 15 interleaved rounds).

The rest of stage 1 is:

- UTF-8 validation of non-ASCII blocks with `u8x64` compares (Rattle's optimizer emits AVX2 for these);
- the mask arithmetic, including a prefix XOR by shifts instead of VPCLMULQDQ (absent from Rattle's x86
  model).

## Where the time goes

`perf` could not be used: the VM exposes no hardware performance counters, and no `perf` binary could be
installed. These replaced `perf stat` / `perf record`:

- **Cycles:** TSC cycles per byte, measured with `rdtsc` around each iteration (the table above).
- **Profile:** a small `ptrace` sampler that interrupts the process about every 100 µs and records the
  instruction pointer. Samples are mapped to symbols with `nm`, and hot instructions are read with
  `objdump -d`.

Share of samples by function in the proved binary at commit `4d992906` (old host, before `flatten16` stored 16 entries per block). Inlined code is counted
in its caller: number parsing, including Eisel–Lemire for numbers without an exponent, is part of
`stage2`, and `masked` is part of `stage1::index`.

| Function | twitter | canada | citm_catalog |
|---|---:|---:|---:|
| `stage1::index` (masks, UTF-8, the last blocks' positions) | 33.6% | 7.4% | 22.4% |
| `classify` (verified AVX-512 machine code) | 11.2% | 5.9% | 16.4% |
| `flatten16` (verified AVX-512 machine code) | 13.2% | 5.9% | 17.2% |
| `stage2` (tape, grammar, numbers) | 36.2% | 80.7% | 43.8% |
| `unescape` | 5.4% | – | – |

On canada, most of the time goes to numbers inside `stage2`: three 8-byte SWAR digit chunks per float,
then Eisel–Lemire's 64×64-bit multiply. The digit chunks are now about 15 instructions each (load, XOR
'0', a 4-op digit test, shift, three multiply steps). Two changes were measured and dropped because they
gave no gain:

- loading the first 16 fraction bytes as two independent chunks;
- inlining the general `eisel_lemire`.

## What each optimization gave

Full parse, GB/s, measured on the same machine as each change landed:

| Step | twitter | canada | citm |
|---|---:|---:|---:|
| Verified parser before tuning (u8x64 stage 1) | 1.60 | 0.67 | 2.07 |
| Digits eight at a time, unescape eight bytes at a time | 1.90 | 0.72 | 2.14 |
| AVX-512 `classify` kernel, proved | 2.19 | 0.76 | 2.50 |
| Number parsing inlined into stage 2 | 2.24 | 0.84 | 2.67 |
| Unescape 64 bytes a step with a vector compare | 2.33 | 0.83 | 2.67 |
| AVX-512 `flatten16` kernel, proved (A/B on a slower day: 2.36 / 0.79 / 2.34 before) | 2.47 | 0.82 | 2.37 |

The later steps landed on slower days, when absolute speeds were 15–45% below the figures above. They
are given as gains in interleaved same-day A/B runs against the build before each step (best of 21–25
rounds each side):

| Step | twitter | canada | citm |
|---|---:|---:|---:|
| Test the byte after an atom with a 128-bit mask (`ends_atom`) | +0.6 to +2.6% | +2.5% | +0.7 to +2.4% |
| Number parser returns the tape tag and bits, not an enum | +1.0% | +2.4 to +8.6% | +2.5% |
| Eisel-Lemire specialised for numbers without an exponent | +0.6% | +0.7% | +0.6% |
| Container kind kept in the stack entry, not read from the tape | +1.0% | 0% | +1.3% |
| First integer chunk sets w without a multiply | +1.3% | +0.5% | +0.6% |
| Digit chunks XOR '0' once: 4-op digit test, no fill or mask | +0.6% | +7.8% | +2.4% |
| No clamp to the input's end in each digit chunk (one repair after) | −1.2% | +6.3% | 0% |
| Leaner UTF-8 validation (any byte ≥ 0xC0 a lead; E0/ED/F0/F4 checks only when present) | +5.5% | 0% | +1.5% |
| `flatten16` stores 16 entries for a block with at most 16 structurals, 64 otherwise | +8.2% | +3.2% | +7.1% |

Together these took canada.json from −3.1% against simd-json's tape API to +16%, citm from +6% to
+16%, and twitter from +9% to +14% on the old host. On the new host, with the last step, the margins are
+23%, +30% and +25% (the table at the top). The two digit-chunk steps cut instructions from every 8-byte chunk of
digits; canada's floats have three chunks each.

Also tried without gain:
- a branchless `leading_digits` (canada −9%: the `n == 8` branch predicts well, since canada's
  fractions are 14 or 15 digits);
- a loop that reads an all-number array without a stack entry (canada −1%);
- moving the exponent and slow paths of the number parser into a separate function (it was inlined
  back, with more stack traffic; canada −1%);
- pushing a number's two tape words with one `extend_from_slice` (no change);
- indexing stage 1's group of 16 blocks by a block counter instead of `b / 6` (stage 1 −3% to −7%: the
  loop is at the edge of the register budget, and its carries already spill).

## Setup and fairness

- **CPU:** Intel Xeon @ 2.10 GHz, Emerald Rapids (cloud VM, 4 vCPUs; earlier results in this file:
  a 2.30 GHz Xeon), with AVX-512 F/BW/VL/DQ/CD/VBMI2/VNNI/VPOPCNTDQ.
  Every run is pinned to one core with `taskset -c 0`.
- **simd-json 0.19.0:** built with `cargo build --release` and `-C target-cpu=native` (from
  `.cargo/config.toml`), with `lto = "fat"` and `codegen-units = 1`, on rustc 1.97.0.
  - Tape: `fill_tape_padded` with reused `Buffers`.
  - DOM: `to_borrowed_value_with_buffers`.
- **Rattle** at commit `7ff3277`: `bazel build //cli:json_cli`, which is proved, O3 and whole-program,
  for `x86-64-v4+vbmi2+vnni+vpopcntdq`.
- **Same work on both sides:**
  - The input is in memory.
  - Each iteration parses the whole file. In NDJSON mode it parses each line as its own document, in
    place, with the following bytes as padding.
  - simd-json gets a fresh copy of the input each iteration (outside the timed region), since it parses
    in place.
  - Rattle never writes to its input.
  - Both produce a tape with unescaped strings and parsed numbers.
- **Timing:** each run does `ITERS + 2` iterations, drops the first two, and reports the median.
  `run_bench.py` reports the median of 7 such runs. `interleave.py` takes rounds in turns and prints both
  the best and the median round of each side and the median of per-round ratios (the table at the top uses 25 rounds).
- **NDJSON input:** generated by `bench/scripts/gen_ndjson.py`, about 100 MB of homogeneous 10-field log
  objects. It includes escapes, non-ASCII text, integers, floats, booleans and nulls.

To reproduce:

```bash
python3 bench/interleave.py rattle_json/bazel-bin/cli/json_cli 25
```

```bash
cd bench && python3 run_bench.py --rounds 7 --rattle ../rattle_json/bazel-bin/cli/json_cli
```

`--proto ../proto/target/release/jsonproto` adds the early Rust prototype of the same design, which has
none of the later tuning.
