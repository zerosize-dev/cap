# cap: a verified JSON parser that outruns yyjson and simdjson On-Demand

An RFC 8259 JSON parser written in [Rattle](https://github.com/anthropics/rattle). Every function,
including nine hand-written AVX-512 kernels, is checked by Rattle's verifier:

- no out-of-bounds indexing, no overflow and no panics;
- the machine code is proved to compute its specified output.

It parses in two stages, like simdjson:

- stage 1 builds a structural index with AVX-512;
- stage 2 walks the index into a tape, with SWAR integer parsing and Eisel–Lemire for floats.

An optional fast path handles homogeneous NDJSON.

## Speed

Single core, pinned, on an Intel Xeon with AVX-512, with every parser built for the native CPU. The
table gives the median of per-round ratios over 25 rounds, with the parsers taking turns. Positive means
Rattle is faster:

| Dataset | vs simd-json (Rust) | vs simdjson DOM (C++) | vs simdjson On-Demand (C++) | vs yyjson (C) |
|---|---:|---:|---:|---:|
| twitter.json | +99.8% | −14.5% | +35.0% | +46.2% |
| canada.json | +43.5% | −7.4% | +26.4% | +10.4% |
| citm_catalog.json | +88.1% | +0.6% | +30.2% | +58.4% |
| 100 MB NDJSON (general parser) | +81.0% | −9.8% | +31.0% | +6.1% |

Rattle is ahead of simd-json, simdjson On-Demand and yyjson (also in situ) on every dataset. It is level
with simdjson DOM on citm_catalog and behind it on the other three. On twitter nearly all of the
difference is in stage 1. The NDJSON schema fast path (1.46 GB/s) is ahead of simdjson DOM (1.40 GB/s) on
these logs.

Method, absolute speeds, stage 1 alone and the profile: [BENCHMARKS.md](BENCHMARKS.md).

## Correctness

Passes all 318 files of [JSONTestSuite](https://github.com/nst/JSONTestSuite) with exact value
comparison against Python's `json`, plus differential fuzzing (`tests/`).

## Layout

- `rattle_json/`: the parser (`json/src`), its specs and proofs (`json/specs`, `json/proofs`) and the
  CLI. See [rattle_json/README.md](rattle_json/README.md) for what is proved.
- `bench/`: benchmark harnesses and the simd-json, simdjson and yyjson baselines.
- `tests/`: test-suite runner and fuzzers.
- `proto/`: an early Rust prototype of the design.

## Build and test

```bash
cd rattle_json && bazel build //cli:json_cli
```

```bash
python3 tests/run_suite.py rattle_json/bazel-bin/cli/json_cli --values
```
