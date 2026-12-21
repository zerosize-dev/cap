# Benchmarks: verified Rattle JSON parser vs simd-json

## Result

All Rattle numbers come from the **proved** build. Rattle runs `asm fn` machine code only when its proof
checks, so the two AVX-512 kernels measured here (`classify` and `flatten16`) are the verified ones.

Median of 11 rounds, simd-json tape and Rattle taking turns (`bench/interleave.py`; the schema row from
9 rounds the same way). Cycles are TSC cycles (2.30 GHz) per input byte.

| Dataset | simd-json tape | **Rattle tape** | cycles/byte (simd-json / Rattle) | Rattle vs simd-json tape |
|---|---:|---:|---:|---:|
| twitter.json (631 KB) | 2.267 GB/s | **2.466 GB/s** | 1.01 / 0.93 | **+8.8%** |
| canada.json (2.25 MB) | 0.843 GB/s | 0.817 GB/s | 2.73 / 2.82 | −3.1% |
| citm_catalog.json (1.73 MB) | 2.281 GB/s | **2.413 GB/s** | 1.01 / 0.95 | **+5.8%** |
| logs.ndjson (100 MB), schema fast path | 0.892 GB/s | **1.524 GB/s** | 2.58 / 1.51 | **+70.9%** |
| logs.ndjson (100 MB), general parser | 0.871 GB/s | 0.867 GB/s | 2.64 / 2.65 | −0.5% |

Rattle is ahead of simd-json's tape API on 3 of the 4 datasets: twitter, citm_catalog, and NDJSON with
the schema fast path. It is behind on canada.json, which is almost all floats. Rattle is ahead of
simd-json's DOM API on all four (full table below).

Notes on the table:

- **The NDJSON win depends on the schema fast path.** The schema is specific to these logs. Through the
  general parser, Rattle and simd-json are level on NDJSON.
- **The host is noisy.** The VM sometimes slows down for tens of seconds, which can cost a parser a
  third of its speed for a round. Taking turns spreads those spells over both parsers. A run of
  `bench/run_bench.py`, which runs each parser's rounds back to back, can put a whole spell on one side.

## Full table

From `bench/run_bench.py --rounds 7` (`bench/results.md`, `bench/results.json`). This includes the DOM
API. Each parser's rounds ran back to back, and a slow spell of the host fell on simd-json's twitter
tape rounds (1.36–2.25 GB/s), so use the table above to compare the tape APIs.

| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.692 | 3.32 | -64.6% | +0.0% |
| twitter.json | simd-json tape | 1.955 | 1.18 | +0.0% | +182.5% |
| twitter.json | Rattle tape | 2.390 | 0.96 | +22.3% | +245.4% |
| canada.json | simd-json DOM | 0.313 | 7.35 | -61.6% | +0.0% |
| canada.json | simd-json tape | 0.816 | 2.82 | +0.0% | +160.7% |
| canada.json | Rattle tape | 0.821 | 2.80 | +0.6% | +162.3% |
| citm_catalog.json | simd-json DOM | 0.569 | 4.04 | -76.2% | +0.0% |
| citm_catalog.json | simd-json tape | 2.393 | 0.96 | +0.0% | +320.6% |
| citm_catalog.json | Rattle tape | 2.459 | 0.94 | +2.8% | +332.2% |
| logs.ndjson (100 MB) | simd-json DOM | 0.449 | 5.12 | -46.3% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.836 | 2.75 | +0.0% | +86.2% |
| logs.ndjson (100 MB) | Rattle tape | 0.898 | 2.56 | +7.4% | +100.0% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.455 | 1.58 | +74.0% | +224.1% |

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

Share of samples by function in the proved binary. Inlined code is counted in its caller: number parsing
is part of `stage2`, and `masked` is part of `stage1::index`.

| Function | twitter | canada | citm_catalog |
|---|---:|---:|---:|
| `stage1::index` (masks, UTF-8, the last blocks' positions) | 31.5% | 5.8% | 16.1% |
| `classify` (verified AVX-512 machine code) | 14.5% | 6.5% | 18.4% |
| `flatten16` (verified AVX-512 machine code) | 13.6% | 5.8% | 14.4% |
| `stage2` (tape, grammar, numbers) | 35.5% | 62.2% | 50.9% |
| `number::eisel_lemire` | – | 19.7% | – |
| `unescape` | 4.6% | – | – |

On canada, about two thirds of the time goes to numbers: SWAR digits inside `stage2`, then Eisel–Lemire.
The hot instructions are the three dependent multiplies of the 8-digit SWAR conversion. Two changes were
measured and dropped because they gave no gain:

- loading the first 16 fraction bytes as two independent chunks;
- inlining `eisel_lemire`.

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

Two later steps landed on a throttled day, when absolute speeds were 20–45% below the figures above, so
they are given as gains in interleaved same-day A/B runs (best of 21–25 rounds each side) instead:

| Step | twitter | canada | citm |
|---|---:|---:|---:|
| Test the byte after an atom with a 128-bit mask (`ends_atom`) | +0.6 to +2.6% | +2.5% | +0.7 to +2.4% |
| Number parser returns the tape tag and bits, not an enum | +1.0% | +2.4 to +8.6% | +2.5% |

On that day an interleaved run with both steps (`interleave.py`, 15 rounds, best round of each side)
put canada.json level with simd-json's tape API (+0.3%), up from −3.1% in the table at the top.
That table has not been rerun with these two steps: the host was too throttled for a clean run.

Also tried that day without gain: a branchless `leading_digits` (canada −9%: the `n == 8` branch
predicts well, since canada's fractions are 14 or 15 digits) and a loop that reads an all-number array
without a stack entry (canada −1%).

The VM's timing varies by roughly ±5% between runs. The final table comes from one interleaved run of
all parsers, 7 rounds each.

## Setup and fairness

- **CPU:** Intel Xeon @ 2.30 GHz (cloud VM, 4 vCPUs), with AVX-512 F/BW/VL/DQ/CD/VBMI2/VNNI/VPOPCNTDQ.
  Every run is pinned to one core with `taskset -c 0`.
- **simd-json 0.19.0:** built with `cargo build --release` and `-C target-cpu=native` (from
  `.cargo/config.toml`), with `lto = "fat"` and `codegen-units = 1`, on rustc 1.97.0.
  - Tape: `fill_tape_padded` with reused `Buffers`.
  - DOM: `to_borrowed_value_with_buffers`.
- **Rattle** at commit `3237c149`: `bazel build //cli:json_cli`, which is proved, O3 and whole-program,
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
