# Benchmarks: verified Rattle JSON parser vs simdjson, yyjson and simd-json

## Result

All Rattle numbers come from the **proved** build. Rattle runs `asm fn` machine code only when its proof
checks, so the nine AVX-512 kernels measured here are the verified ones.

`bench/compare.py` runs every parser once per round, in turn, for 25 rounds, all pinned to core 0. A
slow spell of the host therefore hits every parser alike. Each run reports the median of its iterations.
The column is the median of the per-round ratios, Rattle over the other parser: **positive means Rattle
is faster**.

| Dataset | simd-json tape (Rust) | simdjson DOM (C++) | simdjson On-Demand (C++) | yyjson (C) | yyjson in situ (C) |
|---|---:|---:|---:|---:|---:|
| twitter.json (631 KB) | **+99.8%** | −14.5% | **+35.0%** | **+46.2%** | **+31.9%** |
| canada.json (2.25 MB) | **+43.5%** | −7.4% | **+26.4%** | **+10.4%** | **+1.5%** |
| citm_catalog.json (1.73 MB) | **+88.1%** | **+0.6%** | **+30.2%** | **+58.4%** | **+37.8%** |
| logs.ndjson (100 MB), general parser | **+81.0%** | −9.8% | **+31.0%** | **+6.1%** | – |

- **Rattle beats every parser here on every dataset except simdjson DOM.**
  - Against simdjson DOM it is level on citm_catalog.
  - It is behind on twitter, canada and NDJSON.
- On NDJSON, simdjson's batched `parse_many` (`simdjson-dom-many`) was slower than parsing line by line:
  Rattle is **+6.2%** against it.
- **Rattle's NDJSON schema fast path** writes the same tape for these logs. It ran at 1.462 GB/s median
  (best 1.633), against simdjson DOM's 1.398 (best 1.545). That is +4.6% by the medians.

Absolute speeds from the same run, GB/s, median round / best round:

| Dataset | **Rattle tape** | simd-json tape | simdjson DOM | simdjson On-Demand | yyjson | yyjson in situ |
|---|---:|---:|---:|---:|---:|---:|
| twitter.json | **3.303 / 3.727** | 1.631 / 1.783 | 3.925 / 4.345 | 2.433 / 2.748 | 2.240 / 2.543 | 2.560 / 2.753 |
| canada.json | **0.980 / 1.034** | 0.684 / 0.709 | 1.059 / 1.107 | 0.771 / 0.807 | 0.886 / 0.932 | 0.967 / 0.999 |
| citm_catalog.json | **3.099 / 3.863** | 1.758 / 1.973 | 3.242 / 3.939 | 2.351 / 2.845 | 2.154 / 2.452 | 2.188 / 2.909 |
| logs.ndjson | **1.284 / 1.429** | 0.717 / 0.794 | 1.398 / 1.545 | 0.970 / 1.052 | 1.232 / 1.320 | – |

How each parser is measured:

- **simdjson DOM** builds a tape much like Rattle's, so it is the closest comparison.
- **simdjson On-Demand** is measured with a full traversal that reads every value, since that is the work
  a full parse does. It is faster when a program reads only some fields.
- **yyjson** builds a DOM of 16-byte values. In situ, it unescapes strings into the input. The input is
  copied before each iteration, outside the timed region.
- **simd-json** is the Rust port of simdjson. It is measured through its tape API (`fill_tape_padded`).

**The host is noisy.** The VM sometimes slows down for tens of seconds, which can cost a parser a third of
its speed for a while. The paired ratios hold better than the absolute speeds.

## Before and after the last round of tuning

The build before this round (`50024d3`) against the current one, taking turns. GB/s, the best of 11
rounds for the three files and of 7 for NDJSON. Each run reports the median of its iterations.

| Dataset | Before | Now | Gain |
|---|---:|---:|---:|
| twitter.json | 2.384 | 3.780 | +59% |
| canada.json | 0.885 | 1.033 | +17% |
| citm_catalog.json | 2.527 | 3.787 | +50% |
| logs.ndjson, general parser | 0.799 | 1.339 | +68% |

Before this round, Rattle was 21–47% behind simdjson DOM on every dataset. It was also behind yyjson on
three of them.

## Stage 1 alone

`json_cli stage1 FILE 300` runs only Rattle's structural index: classification, string and escape
masks, UTF-8 validation and the positions. `cbaseline simdjson-stage1` runs simdjson's stage 1, which
does the same work. The two took turns for 9 rounds. GB/s, best round / median round:

| Dataset | Rattle stage 1 | simdjson stage 1 |
|---|---:|---:|
| twitter.json | 8.08 / 8.05 | 12.16 / 12.09 |
| canada.json | 10.65 / 10.25 | 12.04 / 10.52 |
| citm_catalog.json | 11.09 / 10.76 | 12.37 / 11.68 |

On twitter, nearly all of the gap to simdjson DOM is in stage 1. Per parse, simdjson's stage 1 is about
26 µs faster (52 µs against 78 µs, by the medians). simdjson DOM is 24–30 µs faster overall (by the best
or the median round of the table above). So the two stage 2s take about the same time.

What makes Rattle's stage 1 slower on twitter:

- Most of twitter's 1 KiB groups have a byte of 0x80 or more: 65% of groups, though only 23% of blocks.
  Rattle validates UTF-8 a group at a time, so it checks the whole group.
- Rattle's x86 model has no carry-less multiply, so the in-string mask is a prefix XOR built from shifts.

## Where the time goes

`perf` could not be used: the VM exposes no hardware performance counters. A small `ptrace` sampler
stands in for it:

- it interrupts the process about every 200 µs and records the instruction pointer;
- samples are mapped to symbols with `nm`.

Share of samples by function in the current proved build. Inlined code is counted in its caller: number
parsing is part of `stage2`, and the per-block mask code is part of `stage1::index`. `asm` marks a proved
AVX-512 kernel.

| Function | twitter | canada | citm_catalog | logs.ndjson |
|---|---:|---:|---:|---:|
| `stage2` (tape, grammar, numbers) | 44.8% | 88.8% | 58.8% | 38% |
| `unescape` | 8.2% | – | – | 3% |
| `classify` / `classify4` (asm) | 10.9% | 4.9% | 19.8% | 15.5% |
| `index8p` + `index8` (asm) | 11.2% | 3.0% | 8.8% | – |
| `flatten16` / `flatten4` (asm) | 7.8% | 2.1% | 8.1% | 7.8% |
| `classify_utf8` + `utf8_8` (asm) | 7.9% | – | 0.6% | – |
| `stage1::index` (carries, glue, per-block masks) | 7.9% | 0.9% | 3.2% | 16% |

Notes on the profile:

- **canada.json is almost all floats.** Nearly all of its time goes to the number parser inside
  `stage2`. That parser reads digits eight at a time with SWAR, then uses Eisel–Lemire. A short form
  reads 5^-k and the binary power from a table.
- **NDJSON lines are 128 to 255 bytes long.** Each line is too short for the 1 KiB group path, so stage
  1 takes four 64-byte blocks a call (`classify4`, `flatten4`). Most of `classify4`'s share is the first
  load of each line from memory: 100 MB does not fit in cache.

## The kernels

Rattle's optimizer emits AVX2 for portable `u8x64` code. The hot loops of stage 1 are therefore written
as `asm fn` machine code for `x86-64-v4+vbmi2`. Each one has:

- a contract stating its exact output;
- a proof that the instructions compute that output;
- a proof that a plain Rattle reference body meets the same contract.

| Kernel | Work | Used for |
|---|---|---|
| `classify` | six byte-class masks of 16 blocks, by two `vpermb` table lookups | inputs of 1 KiB or more |
| `classify4` | the same for 4 blocks | NDJSON lines and the tail of an input |
| `classify1` | the same for 1 block | the last blocks of an input |
| `index8p` | eight blocks' structural marks and string and scalar carries, one block a lane, for halves with no backslash | groups |
| `index8` | the same, following escapes, with the escaped closes | halves with a backslash |
| `classify_utf8` | five UTF-8 range masks and a special-lead mask per block, for 16 blocks | groups with a byte of 0x80 or more |
| `utf8_8` | UTF-8 errors and carries of eight blocks from those masks | the same |
| `flatten16` | positions of the marks of 16 blocks, by `vpcompressb`, widened to 32 bits plus the base | groups |
| `flatten4` | the same for 4 blocks | NDJSON lines and tails |

## Steps of the last round

Each step was proved, checked against JSONTestSuite and the fuzzers, and kept only if an interleaved
A/B run showed a gain:

1. **`classify` by two `vpermb` tables.** Carries are kept in locals, and UTF-8 is validated in a second
   pass per group.
2. **Skipping the escape logic** in blocks with no backslash and no carry in.
3. **`classify_utf8`**, a kernel for the UTF-8 range masks.
4. **Class-major masks, eight blocks a lane vector.** Stage 2 writes the tape by index into a
   preallocated buffer.
5. **Keys parsed in place** after `{` and `,`. The container kind is kept in a local.
6. **`index8p`**: eight blocks' marks and carries per call.
7. **`index8`**: halves with backslashes, following escapes across the eight blocks.
8. **`utf8_8`**: UTF-8 of eight blocks at a time.
9. **Escapes by a table.** The benches also report their best iteration, and `cbaseline` gains
   simdjson's stage 1 alone.
10. **Short Eisel–Lemire** reads 5^-k and the binary power from a table of twenty rows.
11. **Kernel constants loaded from tables.** `classify` and `classify_utf8` take their constants from
    memory, which leaves port 5 to the blocks.
12. **`classify1` for blocks under a group,** and the last block read in place: NDJSON +15%.
13. **`flatten4`** lays out the positions of an input under a group four blocks at a time: NDJSON +25%.
14. **`classify4`** classifies four blocks a call under a group: NDJSON +3%.

Tried in this round and dropped:

- running the UTF-8 pass per quarter or half group instead of per group;
- a separate tail path for the last group;
- `index8p` on lane-copied masks for NDJSON lines;
- a larger index buffer;
- touching the input ahead of the parse;
- `#[inline(never)]` on the short Eisel–Lemire path (canada −4%);
- moving the scalar rest of stage 1 into its own function;
- two ideas measured first as C models of the same instruction sequences, and not built because the gain
  was too small:
  - `classify` storing each mask straight from its mask register (`kmovq m64, k`) instead of through a
    general register: no change, about 30 GB/s either way;
  - `unescape` finding each next backslash in the mask of the current 64-byte window instead of with a
    new load and compare: 8.2 → 6.1 µs per parse of twitter, about 1% of the whole parse;
- padding to shift the alignment of `stage2`. The code's offset modulo 64 moves speed by 2–4%, and the
  unpadded build was the best of five offsets.

## Setup and fairness

- **CPU:** Intel Xeon @ 2.10 GHz, Sapphire/Emerald Rapids class (cloud VM, 4 vCPUs), with AVX-512
  F/BW/VL/DQ/CD/VBMI/VBMI2/VNNI/VPOPCNTDQ. Every run is pinned to one core with `taskset -c 0`.
- **simdjson 5.5.0 and yyjson 0.13.0:** built by `bench/cbaseline/build.sh` with `-O3 -march=native`.
  simdjson selects its `icelake` (AVX-512) kernel.
- **simd-json 0.19.0:** `cargo build --release` with `-C target-cpu=native`, `lto = "fat"` and
  `codegen-units = 1`, on rustc 1.97.0.
- **Rattle** at the commit that carries this file: `bazel build //cli:json_cli`, which is proved, O3 and
  whole-program, for `x86-64-v4+vbmi2+vnni+vpopcntdq`.
- **Same work on every side:**
  - The input is in memory.
  - Each iteration parses the whole file.
  - In NDJSON mode every parser parses each line as its own document, except `simdjson-dom-many`, which
    takes the whole file.
  - Parsers that write to their input get a fresh copy each iteration, outside the timed region. Rattle
    never writes to its input.
  - Rattle and simd-json produce a tape with unescaped strings and parsed numbers. simdjson DOM produces
    its tape, yyjson its DOM. On-Demand reads every value.
- **Timing:** each run does `ITERS + 2` iterations, drops the first two, and reports the median and the
  best iteration. `compare.py` uses the median.
- **NDJSON input:** generated by `bench/scripts/gen_ndjson.py`: about 100 MB of homogeneous 10-field log
  objects, 128 to 255 bytes a line. It has escaped quotes in some strings (one line in five), integers,
  floats and timestamps, and is all ASCII.

To reproduce (build the C/C++ baselines first with `bench/cbaseline/build.sh`, and simd-json's with
`cargo build --release` in `bench/simdjson-baseline`):

```bash
python3 bench/compare.py rattle_json/bazel-bin/cli/json_cli 25
```

```bash
taskset -c 0 rattle_json/bazel-bin/cli/json_cli stage1 bench/data/twitter.json 300
```

```bash
taskset -c 0 bench/cbaseline/cbaseline simdjson-stage1 bench/data/twitter.json --iters 300
```

`bench/interleave.py` (Rattle against simd-json only) and `bench/run_bench.py` (each parser's rounds back
to back) are older harnesses. They are kept for the early Rust prototype (`--proto`).

## Earlier steps

The steps before the last round, when simd-json was the only baseline.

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
+16%, and twitter from +9% to +14%. With the last step they were +21%, +24% and +32%. The two digit-chunk steps cut instructions from every 8-byte chunk of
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

