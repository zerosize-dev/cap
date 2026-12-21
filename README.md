# cap: a verified JSON parser faster than simd-json

An RFC 8259 JSON parser written in [Rattle](https://github.com/anthropics/rattle). Every function,
including two hand-written AVX-512 kernels, is checked by Rattle's verifier: no out-of-bounds indexing,
no overflow, no panics, and the machine code is proved to compute its specified output.

It parses in two stages, like simdjson: stage 1 builds a structural index with AVX-512, and stage 2
walks it into a tape, with SWAR integer parsing and Eisel–Lemire for floats. An optional fast path
handles homogeneous NDJSON.

## Speed

Single core, x86-64 with AVX-512, every parser built for the native CPU. Median of per-round ratios,
parsers taking turns; positive means Rattle is faster:

| Dataset | vs simd-json (Rust) | vs simdjson DOM (C++) | vs yyjson |
|---|---:|---:|---:|
| twitter.json | +31.6% | −43.8% | −2.5% |
| canada.json | +20.7% | −20.9% | −7.9% |
| citm_catalog.json | +24.4% | −33.4% | +9.7% |
| 100 MB NDJSON (general parser) | +5.7% | −46.8% | −39.4% |

Rattle beats simd-json on every dataset, but not yet simdjson's C++ original or yyjson. A schema fast
path for homogeneous NDJSON doubles Rattle's NDJSON speed, about level with simdjson DOM. Method, full
tables and profile: [BENCHMARKS.md](BENCHMARKS.md).

## Correctness

Passes all 318 files of [JSONTestSuite](https://github.com/nst/JSONTestSuite) with exact value
comparison against Python's `json`, plus differential fuzzing (`tests/`).

## Layout

- `rattle_json/`: the parser (`json/src`), its specs and proofs (`json/specs`, `json/proofs`) and the
  CLI. See [rattle_json/README.md](rattle_json/README.md) for what is proved.
- `bench/`: benchmark harness and the simd-json baseline.
- `tests/`: test-suite runner and fuzzers.
- `proto/`: an early Rust prototype of the design.

## Build and test

```bash
cd rattle_json && bazel build //cli:json_cli
```

```bash
python3 tests/run_suite.py rattle_json/bazel-bin/cli/json_cli --values
```
