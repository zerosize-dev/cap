# Benchmarks: verified Rattle JSON parser vs simd-json

## Result

All Rattle numbers come from the **proved** build. Rattle runs `asm fn` machine code only when its proof
checks, so the two AVX-512 kernels measured here (`classify` and `flatten16`) are the verified ones.

Median of 25 rounds, simd-json tape and Rattle taking turns (`bench/interleave.py`). "Paired" is the
median of the per-round ratios, which is the least sensitive to the host's slow spells; the last column
also gives the change by the median and by each side's best round. Cycles are TSC cycles (2.10 GHz) per
input byte, from the medians.

| Dataset | simd-json tape | **Rattle tape** | cycles/byte (simd-json / Rattle) | Rattle vs simd-json tape: **paired** (median / best) |
|---|---:|---:|---:|---:|
| twitter.json (631 KB) | 1.776 GB/s | **2.335 GB/s** | 1.18 / 0.90 | **+31.6%** (+31.5% / +44.0%) |
| canada.json (2.25 MB) | 0.725 GB/s | **0.875 GB/s** | 2.90 / 2.40 | **+20.7%** (+20.7% / +9.1%) |
| citm_catalog.json (1.73 MB) | 1.823 GB/s | **2.374 GB/s** | 1.15 / 0.88 | **+24.4%** (+30.2% / +29.0%) |
| logs.ndjson (100 MB), general parser | 0.728 GB/s | **0.766 GB/s** | 2.88 / 2.74 | **+5.7%** (+5.2% / +5.1%) |
| logs.ndjson (100 MB), schema fast path | 0.748 GB/s | **1.590 GB/s** | 2.81 / 1.32 | **+110.2%** (+112.6% / +97.6%) |

Rattle is ahead of simd-json's tape API on all four datasets, including NDJSON through the general
parser, and canada.json, which is almost all floats. It is ahead of simd-json's DOM API on all four by
2–4× (full table below). **It is not ahead of simdjson (C++) or yyjson**: see the next section.

Notes on the table:

- **The schema fast path is specific to these logs.** It doubles NDJSON speed. The general-parser row
  shows the gain without it.
- **The host is noisy.** The VM sometimes slows down for tens of seconds, which can cost a parser a
  third of its speed for a round. Taking turns spreads those spells over both parsers. A run of
  `bench/run_bench.py`, which runs each parser's rounds back to back, can put a whole spell on one side.

## Against simdjson (C++) and yyjson

simd-json is a Rust port of simdjson. The C++ original and yyjson are faster than the port, and faster
than Rattle on most datasets. `bench/compare.py` runs every parser once per round, in turn, for 15
rounds; `bench/cbaseline/build.sh` builds simdjson 5.5.0 (its `icelake` kernel is selected) and yyjson
0.13.0 with `-O3 -march=native`. The column is the median of the per-round ratios, Rattle over the other
parser: negative means the other parser is faster.

| Dataset | simd-json tape | simdjson DOM | simdjson On-Demand | yyjson | yyjson in situ |
|---|---:|---:|---:|---:|---:|
| twitter.json | **+21.4%** | −43.8% | −19.7% | −2.5% | −9.5% |
| canada.json | **+18.2%** | −20.9% | **+7.7%** | −7.9% | −13.8% |
| citm_catalog.json | **+15.3%** | −33.4% | −10.1% | **+9.7%** | −11.9% |
| logs.ndjson, general parser | **+6.0%** | −46.8% | −16.3% | −39.4% | – |

- **simdjson DOM** builds a tape much like Rattle's and is the fastest parser here on every dataset. On
  NDJSON its batched `parse_many` was not faster than parsing line by line (−46.0%).
- **simdjson On-Demand** is measured with a full traversal that reads every value, since that is the
  work a full parse does. It is faster when only some fields are read.
- **yyjson** builds a DOM of 16-byte values. In situ, it unescapes strings into the input (copied before
  each iteration, outside the timed region).
- Rattle's NDJSON schema fast path (1.505 GB/s median in this run) is about level with simdjson DOM
  (1.397 GB/s) on these logs.
- This run caught a noisy stretch of the host: Rattle's twitter median was 1.49 GB/s against a best of
  2.84. Each round runs all parsers back to back, so the ratios hold better than the absolute speeds.

## Full table

From `bench/run_bench.py --rounds 7` (`bench/results.md`, `bench/results.json`), with the same build as
the table above. This includes simd-json's DOM API. Each parser's rounds ran back to back, so the table
above is the better comparison of the tape APIs: here a slow spell of the host fell on Rattle's citm
rounds.

| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.664 | 3.16 | -64.0% | +0.0% |
| twitter.json | simd-json tape | 1.845 | 1.14 | +0.0% | +177.9% |
| twitter.json | Rattle tape | 2.421 | 0.87 | +31.2% | +264.6% |
| canada.json | simd-json DOM | 0.282 | 7.44 | -61.2% | +0.0% |
| canada.json | simd-json tape | 0.726 | 2.89 | +0.0% | +157.4% |
| canada.json | Rattle tape | 0.887 | 2.37 | +22.2% | +214.5% |
| citm_catalog.json | simd-json DOM | 0.586 | 3.58 | -69.7% | +0.0% |
| citm_catalog.json | simd-json tape | 1.933 | 1.09 | +0.0% | +229.9% |
| citm_catalog.json | Rattle tape | 1.742 | 1.21 | -9.9% | +197.3% |
| logs.ndjson (100 MB) | simd-json DOM | 0.384 | 5.47 | -50.6% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.777 | 2.70 | +0.0% | +102.3% |
| logs.ndjson (100 MB) | Rattle tape | 0.800 | 2.62 | +3.0% | +108.3% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.555 | 1.35 | +100.1% | +304.9% |

## Stage 1 alone

`json_cli stage1 FILE 300` runs only the structural index: classification, string/escape masks, UTF-8
validation and the index of positions. Median of 7 rounds, the build before `flatten16` and the build that
added it taking turns (on the machine used before this one):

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

Share of samples by function in the proved binary at commit `4695fda` (before `flatten16` stored 16 entries per block). Inlined code is counted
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
+16%, and twitter from +9% to +14%. With the last step they are +21%, +24% and +32% (the table at the top). The two digit-chunk steps cut instructions from every 8-byte chunk of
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

- **CPU:** Intel Xeon @ 2.10 GHz, Emerald Rapids (cloud VM, 4 vCPUs; the step tables below the top
  ones were measured as each change landed, partly on an earlier 2.30 GHz Xeon), with AVX-512 F/BW/VL/DQ/CD/VBMI2/VNNI/VPOPCNTDQ.
  Every run is pinned to one core with `taskset -c 0`.
- **simd-json 0.19.0:** built with `cargo build --release` and `-C target-cpu=native` (from
  `.cargo/config.toml`), with `lto = "fat"` and `codegen-units = 1`, on rustc 1.97.0.
  - Tape: `fill_tape_padded` with reused `Buffers`.
  - DOM: `to_borrowed_value_with_buffers`.
- **Rattle** at commit `63a2c85` (the parser code is unchanged since): `bazel build //cli:json_cli`, which is proved, O3 and whole-program,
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
