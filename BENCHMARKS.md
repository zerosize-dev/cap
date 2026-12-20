# Benchmarks: verified Rattle JSON parser vs simd-json

## Result

All Rattle numbers come from the **proved** build. Rattle runs `asm fn` machine code only when its proof
checks, so the AVX-512 kernel measured here is the verified one.

| Dataset | simd-json DOM | simd-json tape | **Rattle tape** | Rattle vs simd-json tape |
|---|---:|---:|---:|---:|
| twitter.json (631 KB) | 0.864 GB/s | 2.291 GB/s | **2.406 GB/s** | **+5.0%** |
| canada.json (2.25 MB) | 0.361 GB/s | 0.863 GB/s | 0.815 GB/s | −5.6% |
| citm_catalog.json (1.73 MB) | 0.659 GB/s | 2.231 GB/s | **2.497 GB/s** | **+11.9%** |
| logs.ndjson (100 MB), schema fast path | 0.457 GB/s | 0.910 GB/s | **1.617 GB/s** | **+77.7%** |
| logs.ndjson (100 MB), general parser | | | 0.859 GB/s | −5.6% |

Rattle is ahead of simd-json's tape API on 3 of the 4 datasets (twitter, citm_catalog, and NDJSON with
the schema fast path). It is behind on canada.json, which is almost all floats. Rattle is ahead of
simd-json's DOM API on all four.

Notes on the table:

- **The NDJSON win depends on the schema fast path.** The schema is specific to these logs. Through the
  general parser, Rattle is 5.6% behind on NDJSON, the same as on canada.
- **twitter is the narrowest win.** All seven Rattle rounds (2.33–2.42 GB/s) were above the best
  simd-json tape round (2.29 GB/s).

## Full table

From `bench/run_bench.py --rounds 7` (`bench/results.md`, `bench/results.json`). Cycles are TSC cycles
(2.300 GHz) per input byte.

| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.864 | 2.66 | -62.3% | +0.0% |
| twitter.json | simd-json tape | 2.291 | 1.00 | +0.0% | +165.2% |
| twitter.json | Rattle tape | 2.406 | 0.96 | +5.0% | +178.5% |
| twitter.json | Rust prototype (same algorithm) | 1.363 | 1.69 | -40.5% | +57.8% |
| canada.json | simd-json DOM | 0.361 | 6.37 | -58.2% | +0.0% |
| canada.json | simd-json tape | 0.863 | 2.66 | +0.0% | +139.1% |
| canada.json | Rattle tape | 0.815 | 2.82 | -5.6% | +125.8% |
| canada.json | Rust prototype (same algorithm) | 0.551 | 4.17 | -36.2% | +52.6% |
| citm_catalog.json | simd-json DOM | 0.659 | 3.49 | -70.5% | +0.0% |
| citm_catalog.json | simd-json tape | 2.231 | 1.03 | +0.0% | +238.5% |
| citm_catalog.json | Rattle tape | 2.497 | 0.92 | +11.9% | +278.9% |
| citm_catalog.json | Rust prototype (same algorithm) | 1.367 | 1.68 | -38.7% | +107.4% |
| logs.ndjson (100 MB) | simd-json DOM | 0.457 | 5.03 | -49.8% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.910 | 2.53 | +0.0% | +99.1% |
| logs.ndjson (100 MB) | Rattle tape | 0.859 | 2.68 | -5.6% | +88.0% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.617 | 1.42 | +77.7% | +253.8% |
| logs.ndjson (100 MB) | Rust prototype (same algorithm) | 0.956 | 2.41 | +5.1% | +109.2% |

The "Rust prototype" is `proto/`, an early unverified Rust version of the same two-stage design. It was
used to settle the algorithm before it was written in Rattle. It has none of the later tuning and is not
a competitor.

## Stage 1 alone

`json_cli stage1 FILE 300` runs only the structural index: classification, string/escape masks, UTF-8
validation and the index of positions. Median of 5 runs:

| Dataset | Stage 1 GB/s |
|---|---:|
| twitter.json | 4.06 |
| canada.json | 4.32 |
| citm_catalog.json | 5.28 |

This **misses the plan's target of 8 GB/s for stage 1 on twitter**. Before the AVX-512 `classify`
kernel, stage 1 ran at 3.07 / 3.23 / 3.52 GB/s, so the kernel added 32–50%. The remaining stage 1 time
on twitter is split as follows:

- the scalar `tzcnt`/`blsr` loop that writes positions: about 30%;
- UTF-8 validation of non-ASCII blocks with `u8x64` compares: about 14% (Rattle's optimizer emits AVX2
  for these);
- the mask arithmetic, including a prefix XOR by shifts instead of VPCLMULQDQ (absent from Rattle's x86
  model).

A `vpcompressb` version of the position writer was tried in the Rust prototype. It was faster on twitter
but slower on citm on this CPU, so it was not written in Rattle.

## Where the time goes

`perf` could not be used: the VM exposes no hardware performance counters, and no `perf` binary could be
installed. These replaced `perf stat` / `perf record`:

- **Cycles:** TSC cycles per byte, measured with `rdtsc` around each iteration (the table above).
- **Profile:** a small `ptrace` sampler that interrupts the process about every 100 µs and records the
  instruction pointer. Samples are mapped to symbols with `nm`, and hot instructions are read with
  `objdump -d`.

Share of samples by function in the proved binary. Inlined code is counted in its caller: number parsing
is part of `stage2`, and `masked`/`flatten` are part of `stage1::index`.

| Function | twitter | canada | citm_catalog |
|---|---:|---:|---:|
| `stage1::index` (masks, UTF-8, positions) | 45.8% | 12.9% | 31.9% |
| `classify` (verified AVX-512 machine code) | 13.7% | 6.3% | 17.6% |
| `stage2` (tape, grammar, numbers) | 34.2% | 60.9% | 50.1% |
| `number::eisel_lemire` | – | 19.7% | – |
| `unescape` | 5.8% | – | 0.1% |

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
  `run_bench.py` reports the median of 7 such runs.
- **NDJSON input:** generated by `bench/scripts/gen_ndjson.py`, about 100 MB of homogeneous 10-field log
  objects. It includes escapes, non-ASCII text, integers, floats, booleans and nulls.

To reproduce:

```bash
cd bench && python3 run_bench.py --rounds 7 --rattle ../rattle_json/bazel-bin/cli/json_cli --proto ../proto/target/release/jsonproto
```
