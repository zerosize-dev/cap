# cap: a verified AVX-512 JSON parser

An RFC 8259 JSON parser in [Rattle](https://github.com/anthropics/rattle). The verifier checks every
function, including nine hand-written AVX-512 kernels: no out-of-bounds access, overflow or panic, and the
kernels' machine code is proved to compute their specs.

Two stages, as in simdjson: stage 1 indexes the structure with AVX-512; stage 2 builds a tape, with SWAR
integers and Eisel–Lemire floats. NDJSON is parsed line by line, in batches sharing one stage 1 pass, or
by a schema fast path.

## Speed

Single core, pinned, AVX-512 Xeon, all parsers built for the native CPU. Median of per-round ratios over
25 rounds; positive means Rattle is faster.

| Dataset | simdjson DOM (C++) | simdjson On-Demand | yyjson (C) | simd-json (Rust) |
|---|---:|---:|---:|---:|
| twitter.json | −10.2% | +40.9% | +57.4% | +113.5% |
| canada.json | +3.8% | +41.1% | +20.6% | +56.3% |
| citm_catalog.json | +3.6% | +41.3% | +70.3% | +100.4% |
| 100 MB NDJSON, line by line | +2.9% | +58.4% | +21.7% | +102.3% |
| 100 MB NDJSON, batched | +4.3% | +47.1% | +19.6% | +104.8% |

- Ahead of every parser on every dataset, except simdjson DOM on twitter.
- The NDJSON lead over simdjson DOM is within run-to-run noise.
- The twitter gap is in stage 1 (about 69 µs against 52–57 µs); Rattle's stage 2 is the faster of the two.

Method, absolute speeds and profiles: [BENCHMARKS.md](BENCHMARKS.md).

## Correctness

All 318 [JSONTestSuite](https://github.com/nst/JSONTestSuite) files pass, with values compared exactly
against Python's `json`. Differential fuzzers live in `tests/`.

## Layout

- `rattle_json/`: parser, specs, proofs and CLI ([what is proved](rattle_json/README.md))
- `bench/`: harnesses and the simdjson, yyjson and simd-json baselines
- `tests/`: suite runner and fuzzers
- `proto/`: early Rust prototype

## Build and test

```bash
cd rattle_json && bazel build //cli:json_cli
```

```bash
python3 tests/run_suite.py rattle_json/bazel-bin/cli/json_cli --values
```
