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
| twitter.json (631 KB) | **+113.5%** | −10.2% | **+40.9%** | **+57.4%** | **+40.1%** |
| canada.json (2.25 MB) | **+56.3%** | **+3.8%** | **+41.1%** | **+20.6%** | **+12.6%** |
| citm_catalog.json (1.73 MB) | **+100.4%** | **+3.6%** | **+41.3%** | **+70.3%** | **+34.0%** |
| logs.ndjson (100 MB), line by line | **+102.3%** | **+2.9%** | **+58.4%** | **+21.7%** | – |
| logs.ndjson (100 MB), batched | **+104.8%** | **+4.3%** | **+47.1%** | **+19.6%** | – |

- **Rattle beats every parser here on every dataset except simdjson DOM.**
  - Against simdjson DOM it is ahead on batched NDJSON (+4.3%), canada (+3.8%), citm_catalog (+3.6%) and
    line-by-line NDJSON (+2.9%). The NDJSON figures swing by a few percent from run to run: the run before
    this one had line-by-line NDJSON at −2.2% with the same NDJSON code.
  - It is behind on twitter (−10.2% here, −12.0% in the run before). There the whole difference is in
    stage 1.
- **Batched NDJSON** (`bench --ndjson --batch`) runs stage 1 over a 64 KiB window of lines at a time,
  then stage 2 line by line. It was level with Rattle's line-by-line mode in this run (−0.3%), and +9.5% over simdjson's own
  batched `parse_many` (`simdjson-dom-many`).
- **Rattle's NDJSON schema fast path** writes the same tape for these logs. It ran at 1.408 GB/s median
  (best 1.559), against simdjson DOM's 1.376 (best 1.512).

Absolute speeds from the same run, GB/s, median round / best round:

| Dataset | **Rattle tape** | simd-json tape | simdjson DOM | simdjson On-Demand | yyjson | yyjson in situ |
|---|---:|---:|---:|---:|---:|---:|
| twitter.json | **3.742 / 3.935** | 1.739 / 1.803 | 4.149 / 4.356 | 2.599 / 2.751 | 2.356 / 2.526 | 2.635 / 2.788 |
| canada.json | **1.087 / 1.120** | 0.678 / 0.709 | 1.032 / 1.097 | 0.760 / 0.803 | 0.884 / 0.920 | 0.958 / 1.001 |
| citm_catalog.json | **3.668 / 3.948** | 1.839 / 1.943 | 3.610 / 3.918 | 2.699 / 2.818 | 2.213 / 2.368 | 2.711 / 2.917 |
| logs.ndjson | **1.460 / 1.584** | 0.699 / 0.792 | 1.376 / 1.512 | 0.947 / 1.062 | 1.174 / 1.335 | – |
| logs.ndjson, batched | **1.423 / 1.591** | | | | | |

On NDJSON, simdjson's `parse_many` ran at 1.283 / 1.400. The NDJSON rows come from a second run of
`compare.py --only logs.ndjson`, because the full run hit a slow spell of the host on that dataset.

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
| twitter.json | 2.384 | 3.773 | +58% |
| canada.json | 0.898 | 1.031 | +15% |
| citm_catalog.json | 2.571 | 3.830 | +49% |
| logs.ndjson, line by line | 0.797 | 1.374 | +72% |
| logs.ndjson, batched | – | 1.575 | +98% |

Before this round, Rattle was 21–47% behind simdjson DOM on every dataset. It was also behind yyjson on
three of them.

## Stage 1 alone

`json_cli stage1 FILE 300` runs only Rattle's structural index: classification, string and escape
masks, UTF-8 validation and the positions. `cbaseline simdjson-stage1` runs simdjson's stage 1, which
does the same work. The two took turns for 9 rounds. GB/s, best round / median round:

| Dataset | Rattle stage 1 | simdjson stage 1 |
|---|---:|---:|
| twitter.json | 8.87 / 8.82 | 12.14 / 11.02 |
| canada.json | 10.67 / 10.47 | 11.95 / 10.39 |
| citm_catalog.json | 11.00 / 10.62 | 12.05 / 11.49 |

On twitter, most of the gap to simdjson DOM is in stage 1. Per parse, simdjson's stage 1 is 14–20 µs
faster (52 against 71 µs by the best rounds, 57 against 72 by the medians). simdjson DOM is 21–23 µs
faster overall. So the two stage 2s are within a few µs of each other.

What makes Rattle's stage 1 slower on twitter:

- Most of twitter's 1 KiB groups have a byte of 0x80 or more: 65% of groups, though only 23% of blocks.
  Rattle validates UTF-8 a group at a time, so it checks the whole group. This cost about 20 µs a parse;
  the three-mask `classify_utf8` (steps 18 and 19 below) brought it to about 13.
- Rattle's x86 model has no carry-less multiply, so the in-string mask is a prefix XOR built from shifts.
- `classify` is at its floor for six masks a block: seven port-5 compares and lookups, and seven port-0
  mask moves (six `kmovq` to general registers and one `vpmovb2m`). The model has no `kmovq` to memory.

## Where the time goes

`perf` could not be used: the VM exposes no hardware performance counters. A small `ptrace` sampler
stands in for it:

- it interrupts the process about every 200 µs and records the instruction pointer;
- samples are mapped to symbols with `nm`.

Share of samples by function in the proved build. Inlined code is counted in its caller: number
parsing is part of `stage2`, and the per-block mask code is part of `stage1::index`. `asm` marks a proved
AVX-512 kernel. The twitter column is from the current build; the others are from before steps 15–19,
which changed little there.

| Function | twitter | canada | citm_catalog | logs.ndjson |
|---|---:|---:|---:|---:|
| `stage2` (tape, grammar, numbers) | 46.9% | 88.8% | 58.8% | 38% |
| `unescape` | 7.5% | – | – | 3% |
| `classify` / `classify4` (asm) | 13.5% | 4.9% | 19.8% | 15.5% |
| `index8p` + `index8` (asm) | 11.3% | 3.0% | 8.8% | – |
| `flatten16` / `flatten4` (asm) | 7.6% | 2.1% | 8.1% | 7.8% |
| `classify_utf8` + `utf8_8` (asm) | 5.6% | – | 0.6% | – |
| `stage1::index` (carries, glue, per-block masks) | 6.6% | 0.9% | 3.2% | 16% |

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
| `classify_utf8` | three masks per block for 16 blocks: bytes of 0xC0 or more, of 0xE0 or more, and the rare bytes checked another way (C0, C1, E0, ED, F0 to FF) by one `vpermb` table | groups with a byte of 0x80 or more |
| `utf8_8` | UTF-8 errors and carries of eight blocks from those masks; a half with a rare byte goes block by block | the same |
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
15. **NDJSON in batches.** `index_only` runs stage 1 over a 64 KiB window of lines, and `parse_indexed`
    runs stage 2 per line from its part of the index. Stage 2 stops at the line's end and reports how many
    positions it read, so the driver never walks the index. A window that stage 1 refuses is parsed line
    by line, so the results always match line-by-line parsing. `json_cli check-ndjson` compares the two,
    and `tests/ndjson_batch_fuzz.py` fuzzes them against each other. +5.8% over line by line.
16. **The second half of Eisel–Lemire's product out of line.** The short path computes the second
    128-bit product only when the first one's low bits leave the rounding open: canada +3 to +4%.
17. **`unescape` keeps the backslash mask of its current 64-byte window,** and finds the next backslash
    by a shift while it lies in that window: a small gain on twitter.
18. **`classify_utf8` with four masks instead of six.** The bytes that are never leads (C0, C1, F5 to FF)
    join the special leads (E0, ED, F0, F4) in the one `vpermb` table, so the `≥ 0xC2` and `≥ 0xF5`
    compares go. A half with any of these bytes is checked block by block. twitter stage 1 +4.3%, the
    whole parse about +2.5%.
19. **Three masks.** The leads of four bytes (F0 to F4) join that table too, and `utf8_8` counts every
    other lead as one of two or three bytes. In twitter only 6 of the 800 halves that need UTF-8 have one.
    twitter stage 1 another +4%.
20. **The UTF-8 pass of a half group out of line.** `utf8_half` checks the eight blocks of a half in its
    own function, so the group loop keeps its vector constants in registers instead of spilling them:
    twitter about +2%.
21. **Numbers tested second in `stage2`,** right after strings and before containers and atoms: canada +1
    to +3%, batched NDJSON about +6%, the rest level.
22. **A straight-line path for the common decimal.** One to seven integer digits, a point and up to 15
    fraction digits, with no exponent, are read by at most three 8-byte loads with no loop, then go straight
    to the short Eisel–Lemire path; anything else takes the general way. canada +5 to +7%.
23. **Integers of up to seven digits return at once,** from the same first load, when the byte after them
    is not a point or an exponent: citm +2 to +7%, twitter +4%, NDJSON +3 to +4%.
24. **Blocks under a group with no backslash skip the escape logic** (NDJSON lines are parsed this way):
    line-by-line NDJSON +3 to +6% by the best runs.
25. **Integers of 8 to 15 digits by two loads,** the same way: citm's nine-digit ids, citm +8%.
26. **A half group with no byte of 0x80 or more skips the UTF-8 lane kernel,** when no sequence runs into
    it: twitter +1.4%, citm +1.9% (paired medians). Half of twitter's half groups have no such byte.

Tried in this round and dropped:

- `unescape` comparing each loaded window again instead of keeping its backslash mask (the mask lives on
  the stack there): twitter −0.7%, within the noise;
- writing a group's positions before its UTF-8 pass instead of after: twitter +0.6%, citm +0.1%, within the
  noise;
- the scalar `flatten` for groups, to take the positions off port 5: not built, since 48% of twitter's
  blocks have more than eight marks and the eight-or-more branch flips on 31% of neighbouring blocks;
- three code layouts of the current build: none beyond the noise (best: twitter +0.2%, canada +0.1%,
  citm −0.5%);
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
  unpadded build was the best of five offsets;
- a per-block UTF-8 kernel run only on blocks with a byte of 0x80 or more: stage 1 +3.5% on twitter, but
  the whole parse was not faster;
- in batched NDJSON, touching the next window ahead (+1.2% by the medians, within the noise), and windows
  of 16 or 256 KiB (16 KiB level with 64, 256 KiB slower);
- a rewrite of `leading_digits` by one shift (no gain), and testing `k ≤ 4` before the low product word in
  the short Eisel–Lemire path (no change);
- three more ideas measured as C models first:
  - a UTF-8 check on bytes, from loads at offsets −1, −2 and −3 with saturating subtracts and
    `vpternlogq`: 19.2 µs per twitter parse against 15.4 for the four-mask kernel;
  - widening `flatten16`'s compressed bytes with one `vpermt2b` instead of two `vpmovzx`: slower (44.6
    against 42.0 µs over citm's blocks);
  - skipping UTF-8 by half group: only 22% of twitter's halves in high groups are pure ASCII.
- testing for a number by one range check, `c - '-' < 13`, before the digit test: canada −9%;
- the integer path extended to 18 digits by a third load, for twitter's ids: twitter −2%;
- reading `true`, `false` and `null` with one 8-byte load and a compare: level;
- a generic closure in the batched NDJSON driver instead of a function pointer: level within the noise
  once the alignment of `stage2` is counted;
- a vector `unescape` that copies a 64-byte window at a time, measured as a C model: 6.3 → 3.4 µs per
  twitter parse, about 2% of the whole parse, not built.
- running `classify` one group ahead of `index8p`, so that the 64-byte loads of the masks never wait on
  `classify`'s 8-byte stores, measured as a C model: no change (24.6 against 24.9 µs over twitter);
- a one-pass vector `unescape` of a 64-byte window (`vpermt2b` for the escaped bytes, `vpcompressb` to drop
  the backslashes), measured as a C model over twitter's 312 strings with escapes: 10.0 → 8.3 µs, under
  1% of the parse, not built.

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

