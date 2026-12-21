# A verified JSON parser in Rattle

An RFC 8259 JSON parser written in [Rattle](https://github.com/anthropics/rattle). It parses into a tape
in two stages, like simdjson, and every function carries proofs that Rattle's verifier checks:

- `json/src/stage1.rt`, `json/src/classify.rt` and `json/src/positions.rt`: **stage 1** turns the input
  into 64-bit masks and finds the structural positions. Nine AVX-512 kernels, written as machine code, do
  the vector work:
  - `classify`, `classify4` and `classify1` make the six byte-class masks of 16, 4 or 1 blocks with
    `vpermb` lookups;
  - `index8p` and `index8` turn eight blocks' masks into structural marks and carry the in-string and
    scalar state from block to block. `index8` handles halves with a backslash and follows escapes;
  - `classify_utf8` and `utf8_8` validate UTF-8 in groups that hold a byte of 0x80 or more.
    `classify_utf8` makes three masks a block: bytes of 0xC0 or more, of 0xE0 or more, and the rare bytes
    checked another way (C0, C1, E0, ED and F0 to FF), all by one `vpermb` table. `utf8_8` checks eight
    blocks at once from the first two; a half with a byte in the third goes block by block in plain
    Rattle;
  - `flatten16` and `flatten4` write the positions of the marks with `vpcompressb`.

  Inputs of 1 KiB or more go 16 blocks at a time. Shorter inputs, such as NDJSON lines, and the tail of
  an input go four at a time.
- `json/src/lib.rt`: **stage 2** walks the structural index into the tape, checks the grammar, and
  unescapes strings into a side buffer. Plain strings point into the input with no copy.
- `json/src/number.rt`: integers read with SWAR, eight digits at a time; floats use Eisel–Lemire with a
  big-number fallback for exact rounding.
- `json/src/schema.rt`: a speculative fast path for homogeneous NDJSON. It writes the same tape that
  `parse` would, or gives up and lets `parse` run.
- `cli/src/main.rt`: the test and benchmark driver (`check`, `check-ndjson`, `bench`, `stage1` modes).
  `bench --ndjson --batch` parses NDJSON in batches: `Parser::index_only` runs stage 1 once over a 64 KiB
  window of lines, then `Parser::parse_indexed` runs stage 2 for each line from its part of the index.
  Stage 2 stops at the line's end and returns how many positions it used. If stage 1 refuses a window,
  its lines are parsed one at a time, so the results are always those of parsing each line alone.
  `check-ndjson` prints both and compares them.

## What is proved

The crate builds with `proved = True`, so the build fails unless every proof checks:

- **Every function but `Parser::new` is `#[total]`.** It is proved to terminate, and to have no
  out-of-bounds index, no arithmetic overflow and no panic. Indexing compiles without runtime bounds
  checks. Loop invariants are in `json/proofs/Invariants.antt`.
- **The machine code is proved.** Every kernel is an `asm fn` in machine code for
  `x86-64-v4+vbmi2+vnni+vpopcntdq`. Each contract states the exact output (`json/specs/Lib.antt`). Two
  proofs cover each kernel: one that the instructions compute that output, one that a plain Rattle
  reference body meets it.
  - `classify`, `classify4`, `classify1`: `out.new ≡ specs.classify input.now from`, and likewise
    `specs.classify4` and `specs.classify1`: six byte-class masks for each block. `json/proofs/ClassifyCode.antt` runs the code
    symbolically block by block. Its lemmas show that `vpcmpeqb`/`korq` trees and unsigned compares
    give the specified masks. `json/proofs/Classify.antt` proves the reference bodies.
  - `index8p`, `index8`: the marks, the closes of escapes and the returned carry word are each stated
    by a spec over the masks (`specs.plain_index8_out`, `specs.index8_out`, `specs.index8_closes`,
    `specs.index8_word`). The proofs are in `Index8PCode.antt`, `Index8Code.antt`, `Index8P.antt` and
    `Index8.antt`.
  - `classify_utf8`, `utf8_8`: `specs.utf8_classify` and `specs.utf8_8_word`. The proofs are in
    `Utf8Code.antt`, `Utf8LanesCode.antt`, `ClassifyUtf8.antt` and `Utf8Lanes.antt`.
  - `flatten16`, `flatten4`: `idx.new ≡ specs.positions …` (`positions4`) and the new count. Each mark
    writes 16 entries (if it has at most 16 set bits) or 64, from where the last one's set bits end:
    the picked bytes of the table, then zeros, each plus the block's base.
    `json/proofs/FlattenCode.antt` shows that `vpcompressb` gives the picked bytes (`specs.picked`),
    that the `vpmovzx`/`vextracti64x4` steps and `vpaddd` put byte j plus the base in entry j, and that
    `popcnt` counts the set bits. `json/proofs/Flatten.antt` proves the reference bodies, plain bit
    loops.

  Rattle runs the machine code only in a proved build, so the benchmark numbers below come from verified
  code.
- **Contracts on the pieces that move bytes.**
  - `unescape`, `write_utf8` and the number parser state how far they may read and write.
  - `prepare` checks every size that stage 1 relies on.
  - The CLI is proved too. Its `main` is unconfined, so it promises nothing itself, but each call it
    makes into the parser meets that call's `requires`.

### What is not proved, and is tested instead

JSON semantics are not proved: no theorem says that `parse` accepts exactly RFC 8259 or that the tape
holds the right values. Testing covers that:

- `tests/run_suite.py` runs all 318 files of [nst/JSONTestSuite](https://github.com/nst/JSONTestSuite).
  It requires that every `y_` file is accepted and every `n_` file rejected (the `i_` files may go either
  way). With `--values` it compares each accepted document's values with Python's `json`. That covers
  escapes, UTF-8, and doubles bit for bit (with a canonical dump on both sides), and it also checks
  twitter, canada and citm. Current result: 318/318.
- `tests/fuzz_vs_python.py` is a differential fuzzer. It mutates JSON documents (bad escapes, broken
  UTF-8, lone surrogates, odd numbers) and compares acceptance and values with Python.
  `FUZZ_PAD=3000` shifts documents past 1 KiB, so that they go through the AVX-512 path. Current result:
  0 disagreements.

### Known gaps against the original plan

- **No VPCLMULQDQ.** Rattle's x86 model has no carry-less multiply, so the in-string mask is a prefix
  XOR by six shifts (`stage1::prefix_xor`) rather than `vpclmulqdq`.
- **Hand-written kernels for AVX-512 only.** Rattle's optimizer emits AVX2 for portable `u8x64` code, so
  the hot loops of stage 1 are hand-written machine code. The rest of stage 1 is `u64` mask arithmetic.
  There is no AVX2 fallback kernel: the crate targets `x86-64-v4+vbmi2`.
- **Runtime size checks in stage 2.** Some sizes in stage 2 (tape offsets, string buffer room, depth)
  are checked at run time and fail the parse, rather than proved from stage 1's output.
- **A hard-coded schema.** The NDJSON schema (`schema_logs.rt`) is generated by `tools/gen_schema.py`
  for the benchmark's log format. Other inputs fall back to the general parser.

## Building

Rattle's repository is expected at `../../rattle-src/rattle` relative to this directory (see
`MODULE.bazel`), and must be bootstrapped (`make` in that repository). Then:

```bash
bazel build //cli:json_cli
```

builds and proves both crates. The trial below is the quick check while editing (`--only PREFIX`
narrows it):

```bash
bazel run //json:json.dev
```

`--define proofs=off` builds without proofs. That build runs the kernels' slow reference bodies instead
of the machine code, so do not use it for timing.

## Testing

```bash
python3 tests/run_suite.py rattle_json/bazel-bin/cli/json_cli --values --extra bench/data/twitter.json bench/data/canada.json bench/data/citm_catalog.json
```

```bash
FUZZ_PAD=3000 python3 tests/fuzz_vs_python.py rattle_json/bazel-bin/cli/json_cli 3000 1
```

```bash
python3 tests/pad_digits.py rattle_json/bazel-bin/cli/json_cli
```

The last checks numbers that end at the very end of the input, with digits in the padding after it.

```bash
python3 tests/ndjson_batch_fuzz.py rattle_json/bazel-bin/cli/json_cli
```

This one checks batched NDJSON against line-by-line parsing on mutated lines, with windows of 4 KiB and
64 KiB.

(from the repository root, after `git submodule update --init`).

## Benchmarks

See [`../BENCHMARKS.md`](../BENCHMARKS.md).
