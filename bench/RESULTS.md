# Benchmark results

cap = src/cap.rls after the research/core and research/core2 rounds (single core, CAP_NONE).

Intel Xeon @ 2.30GHz (Ice Lake, 4 vCPU, shared cloud VM), Rul 1.2.0 AOT, rustc release + thin LTO, simdjson 3.x (icelake kernel, -O3 -march=native). Median GB/s of 1 s per cell; ✓ = cap's tape equals serde_json's value for that file (untimed gate). json_tape caps input at 512 KiB, hence the — entries.

| file | size | cap | json_tape (Rul stdlib) | simdjson (C++) | simd-json (Rust) | sonic-rs (Rust) | serde_json | cap / json_tape | cap / simdjson |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| twitter.json | 617 KB | 1.344 ✓ | — | 4.821 | 1.551 | 1.311 | 0.243 | — | 0.28× |
| citm_catalog.json | 1687 KB | 1.875 ✓ | — | 4.476 | 1.616 | 1.516 | 0.363 | — | 0.42× |
| canada.json | 2198 KB | 0.709 ✓ | — | 1.329 | 0.664 | 1.027 | 0.256 | — | 0.53× |
| github_events.json | 64 KB | 1.535 ✓ | 0.555 | 5.565 | 1.872 | 1.737 | 0.299 | 2.77× | 0.28× |
| apache_builds.json | 124 KB | 1.285 ✓ | 0.539 | 5.042 | 1.615 | 1.359 | 0.318 | 2.38× | 0.25× |
| instruments.json | 215 KB | 1.109 ✓ | 0.412 | 4.087 | 1.405 | 1.239 | 0.245 | 2.69× | 0.27× |
| numbers.json | 147 KB | 0.681 ✓ | 0.507 | 1.580 | 0.931 | 1.293 | 0.573 | 1.34× | 0.43× |
| random.json | 499 KB | 0.621 ✓ | 0.420 | 3.012 | 1.016 | 1.770 | 0.158 | 1.48× | 0.21× |
| mesh.json | 707 KB | 0.584 ✓ | — | 1.376 | 0.678 | 0.986 | 0.338 | — | 0.42× |
| mesh.pretty.json | 1540 KB | 0.709 ✓ | — | 2.216 | 0.907 | 0.904 | 0.518 | — | 0.32× |
| update-center.json | 521 KB | 1.356 ✓ | — | 4.027 | 1.285 | 2.342 | 0.178 | — | 0.34× |
| twitterescaped.json | 549 KB | 1.405 ✓ | — | 2.885 | 0.976 | 1.745 | 0.214 | — | 0.49× |
| gsoc-2018.json | 3250 KB | 2.431 ✓ | — | 5.051 | 1.779 | 2.142 | 0.734 | — | 0.48× |
| marine_ik.json | 2914 KB | 0.602 ✓ | — | 1.356 | 0.720 | 0.813 | 0.182 | — | 0.44× |
| tree-pretty.json | 34 KB | 1.034 ✓ | 0.371 | 4.398 | 1.563 | 1.371 | 0.242 | 2.79× | 0.24× |