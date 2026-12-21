# A verified JSON parser in Rattle

An RFC 8259 JSON parser written in [Rattle](https://github.com/anthropics/rattle). It parses into a tape
in two stages, like simdjson, and every function carries proofs that Rattle's verifier checks:

- `json/src/stage1.rt`, `json/src/classify.rt` and `json/src/positions.rt`: **stage 1** turns the input
  into 64-bit masks and finds the structural positions. Two AVX-512 kernels, written as machine code, work
  on 1 KiB at a time: `classify` makes the byte-class masks, and `flatten16` writes the positions of the
  structural bits with `vpcompressb`. Between them, masks mark strings, escapes, scalars and control
  characters, and UTF-8 is validated.
- `json/src/lib.rt`: **stage 2** walks the structural index into the tape, checks the grammar, and
  unescapes strings into a side buffer. Plain strings point into the input with no copy.
- `json/src/number.rt`: integers read with SWAR, eight digits at a time; floats use Eisel–Lemire with a
  big-number fallback for exact rounding.
- `json/src/schema.rt`: a speculative fast path for homogeneous NDJSON. It writes the same tape that
  `parse` would, or gives up and lets `parse` run.
- `cli/src/main.rt`: the test and benchmark driver (`check`, `bench`, `stage1` modes).

## What is proved

The crate builds with `proved = True`, so the build fails unless every proof checks:

- **Every function but `Parser::new` is `#[total]`.** It is proved to terminate, and to have no
  out-of-bounds index, no arithmetic overflow and no panic. Indexing compiles without runtime bounds
  checks. Loop invariants are in `json/proofs/Invariants.antt`.
- **The machine code is proved.** `classify` and `flatten16` are `asm fn` machine code for
  `x86-64-v4+vbmi2+vnni+vpopcntdq`. Each contract states the exact output (`json/specs/Lib.antt`), and two
  proofs cover each kernel: one that the instructions compute it, one that the reference body meets it.
  - `classify`: `out.new ≡ specs.classify input.now from`, six byte-class masks for each of 16 blocks.
    `json/proofs/ClassifyCode.antt` runs the code symbolically block by block, and its lemmas show that
    `vpcmpeqb`/`korq` trees and unsigned compares give the specified masks. `json/proofs/Classify.antt`
    proves the reference body.
  - `flatten16`: `idx.new ≡ specs.positions …` and `result ≡ count + entries marks 16`. Each of 16 marks
    writes 16 entries (if it has at most 16 set bits) or 64, from where the last one's set bits end: the
    picked bytes of the table, then zeros, each plus the block's base. `json/proofs/FlattenCode.antt` shows that `vpcompressb` gives the picked
    bytes (`specs.picked`), that the `vpmovzx`/`vextracti64x4` steps and `vpaddd` put byte j plus the base
    in entry j, and that `popcnt` counts the set bits. `json/proofs/Flatten.antt` proves the reference body,
    a plain bit loop.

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
- **Two hand-written kernels.** Rattle's optimizer emits AVX2 for portable `u8x64` code. Only `classify`
  and `flatten16` are hand-written AVX-512. The rest of stage 1 is `u64` mask arithmetic, and UTF-8 validation
  still uses `u8x64` compares, only for blocks with a byte ≥ 0x80. There is no AVX2 fallback kernel; the
  crate targets `x86-64-v4+vbmi2`.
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

(from the repository root, after `git submodule update --init`).

## Benchmarks

See [`../BENCHMARKS.md`](../BENCHMARKS.md).
