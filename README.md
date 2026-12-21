# cap: a verified JSON parser faster than simd-json

An RFC 8259 JSON parser written in [Rattle](https://github.com/anthropics/rattle). Every function,
including two hand-written AVX-512 kernels, is checked by Rattle's verifier: no out-of-bounds indexing,
no overflow, no panics, and the machine code is proved to compute its specified output.

It parses in two stages, like simdjson: stage 1 builds a structural index with AVX-512, and stage 2
walks it into a tape, with SWAR integer parsing and Eisel–Lemire for floats. An optional fast path
handles homogeneous NDJSON.

## Speed

Single core, x86-64 with AVX-512, against simd-json's tape API built with `-C target-cpu=native`
(median of per-round ratios, 25 alternating rounds):

| Dataset | Rattle vs simd-json |
|---|---:|
| twitter.json | +24.9% |
| canada.json | +22.8% |
| citm_catalog.json | +29.9% |
| 100 MB NDJSON (general parser) | +3.8% |
| 100 MB NDJSON (schema fast path) | +124% |

Method, full tables and profile: [BENCHMARKS.md](BENCHMARKS.md).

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
