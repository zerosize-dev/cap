# cap: a verified JSON parser that outruns yyjson and simdjson On-Demand

An RFC 8259 JSON parser written in [Rattle](https://github.com/anthropics/rattle). Every function,
including nine hand-written AVX-512 kernels, is checked by Rattle's verifier:

- no out-of-bounds indexing, no overflow and no panics;
- the machine code is proved to compute its specified output.

It parses in two stages, like simdjson:

- stage 1 builds a structural index with AVX-512;
- stage 2 walks the index into a tape, with SWAR integer parsing and Eisel–Lemire for floats.

NDJSON can be parsed line by line, in batches that share one stage 1 run, or by an optional fast path
for homogeneous lines.

## Speed

Single core, pinned, on an Intel Xeon with AVX-512, with every parser built for the native CPU. The
table gives the median of per-round ratios over 25 rounds, with the parsers taking turns. Positive means
Rattle is faster:

| Dataset | vs simd-json (Rust) | vs simdjson DOM (C++) | vs simdjson On-Demand (C++) | vs yyjson (C) |
|---|---:|---:|---:|---:|
| twitter.json | +113.5% | −10.2% | +40.9% | +57.4% |
| canada.json | +56.3% | +3.8% | +41.1% | +20.6% |
| citm_catalog.json | +100.4% | +3.6% | +41.3% | +70.3% |
| 100 MB NDJSON, line by line | +102.3% | +2.9% | +58.4% | +21.7% |
| 100 MB NDJSON, batched | +104.8% | +4.3% | +47.1% | +19.6% |

Rattle is ahead of simd-json, simdjson On-Demand and yyjson (also in situ) on every dataset. Against
simdjson DOM it is ahead on citm_catalog, canada and NDJSON (the NDJSON lead is within run-to-run
swing), and behind on twitter. On twitter
most of the difference is in stage 1. Batched NDJSON runs stage 1 over 64 KiB of lines at a time; it is
+9.5% over simdjson's own batched `parse_many`. The NDJSON schema fast path (1.41 GB/s) is level with
simdjson DOM (1.38 GB/s) on these logs.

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
