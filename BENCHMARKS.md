# Benchmarks: verified Rattle JSON parser vs simd-json

## Result

All Rattle numbers come from the **proved** build. Rattle runs `asm fn` machine code only when its proof
checks, so the two AVX-512 kernels measured here (`classify` and `flatten16`) are the verified ones.

Median of 15 rounds, simd-json tape and Rattle taking turns (`bench/interleave.py`; the schema row from
9 rounds the same way). The last column also gives the change by each side's best round. Cycles are TSC
cycles (2.30 GHz) per input byte, from the medians.

| Dataset | simd-json tape | **Rattle tape** | cycles/byte (simd-json / Rattle) | Rattle vs simd-json tape (median / best) |
|---|---:|---:|---:|---:|
| twitter.json (631 KB) | 1.851 GB/s | **2.106 GB/s** | 1.24 / 1.09 | **+13.8%** / +14.0% |
| canada.json (2.25 MB) | 0.716 GB/s | **0.830 GB/s** | 3.21 / 2.77 | **+15.9%** / +15.8% |
| citm_catalog.json (1.73 MB) | 1.991 GB/s | **2.313 GB/s** | 1.16 / 0.99 | **+16.2%** / +15.7% |
| logs.ndjson (100 MB), general parser | 0.773 GB/s | **0.876 GB/s** | 2.98 / 2.63 | **+13.3%** / +14.0% |
| logs.ndjson (100 MB), schema fast path | 0.762 GB/s | **1.599 GB/s** | 3.02 / 1.44 | **+109.8%** / +108.3% |

Rattle is ahead of simd-json's tape API on all four datasets, including NDJSON through the general
parser, and canada.json, which is almost all floats. It is ahead of simd-json's DOM API on all four by
2–4× (full table below).

Notes on the table:

- **These figures come from a slower day than the earlier ones.** On this host both parsers ran
  about 15% below the speeds in earlier versions of this file (simd-json canada 0.716 GB/s here, 0.843
  then). Taking turns makes the ratio fair; compare ratios across days, not absolute speeds.
- **The schema fast path is specific to these logs.** It doubles NDJSON speed. The general-parser row
  shows the gain without it.
- **The host is noisy.** The VM sometimes slows down for tens of seconds, which can cost a parser a
  third of its speed for a round. Taking turns spreads those spells over both parsers. A run of
  `bench/run_bench.py`, which runs each parser's rounds back to back, can put a whole spell on one side.

## Full table

From `bench/run_bench.py --rounds 7` (`bench/results.md`, `bench/results.json`), on the same day as the
table above but with the build before the UTF-8 change (commit `a8669979`), so twitter is about 5% below
the current build here. This includes the DOM API. Each parser's rounds ran back to back, and a slow spell of the
host fell on both parsers' twitter rounds (Rattle 1.26–2.01 GB/s), so use the table above to compare the
tape APIs.

| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.682 | 3.37 | -48.5% | +0.0% |
| twitter.json | simd-json tape | 1.325 | 1.74 | +0.0% | +94.3% |
| twitter.json | Rattle tape | 1.397 | 1.65 | +5.4% | +104.8% |
| canada.json | simd-json DOM | 0.298 | 7.72 | -58.0% | +0.0% |
| canada.json | simd-json tape | 0.709 | 3.24 | +0.0% | +137.9% |
| canada.json | Rattle tape | 0.814 | 2.83 | +14.8% | +173.2% |
| citm_catalog.json | simd-json DOM | 0.626 | 3.67 | -68.6% | +0.0% |
| citm_catalog.json | simd-json tape | 1.991 | 1.16 | +0.0% | +218.1% |
| citm_catalog.json | Rattle tape | 2.257 | 1.02 | +13.4% | +260.5% |
| logs.ndjson (100 MB) | simd-json DOM | 0.368 | 6.25 | -52.1% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.769 | 2.99 | +0.0% | +109.0% |
| logs.ndjson (100 MB) | Rattle tape | 0.878 | 2.62 | +14.2% | +138.6% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.621 | 1.42 | +110.8% | +340.5% |

## Stage 1 alone

`json_cli stage1 FILE 300` runs only the structural index: classification, string/escape masks, UTF-8
validation and the index of positions. Median of 7 rounds, the build before `flatten16` and the current
build taking turns:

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

Share of samples by function in the proved binary at the commit measured above. Inlined code is counted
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

Together these took canada.json from −3.1% against simd-json's tape API to +16%, citm from +6% to
+16%, and twitter from +9% to +14% (the table at the top). The two digit-chunk steps cut instructions from every 8-byte chunk of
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

- **CPU:** Intel Xeon @ 2.30 GHz (cloud VM, 4 vCPUs), with AVX-512 F/BW/VL/DQ/CD/VBMI2/VNNI/VPOPCNTDQ.
  Every run is pinned to one core with `taskset -c 0`.
- **simd-json 0.19.0:** built with `cargo build --release` and `-C target-cpu=native` (from
  `.cargo/config.toml`), with `lto = "fat"` and `codegen-units = 1`, on rustc 1.97.0.
  - Tape: `fill_tape_padded` with reused `Buffers`.
  - DOM: `to_borrowed_value_with_buffers`.
- **Rattle** at commit `4d992906`: `bazel build //cli:json_cli`, which is proved, O3 and whole-program,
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
  the best and the median round of each side (the table at the top uses the median of 11).
- **NDJSON input:** generated by `bench/scripts/gen_ndjson.py`, about 100 MB of homogeneous 10-field log
  objects. It includes escapes, non-ASCII text, integers, floats, booleans and nulls.

To reproduce:

```bash
python3 bench/interleave.py rattle_json/bazel-bin/cli/json_cli 11
```

```bash
cd bench && python3 run_bench.py --rounds 7 --rattle ../rattle_json/bazel-bin/cli/json_cli
```

`--proto ../proto/target/release/jsonproto` adds the early Rust prototype of the same design, which has
none of the later tuning.
