# Benchmark results

Intel Xeon @ 2.30GHz (Ice Lake, 4 vCPU, shared cloud VM), Rul 1.2.0 AOT, rustc release + thin LTO, simdjson 3.x (icelake kernel, -O3 -march=native). Median GB/s of 1 s per cell; ✓ = cap's tape equals serde_json's value for that file (untimed gate). json_tape caps input at 512 KiB, hence the — entries.

| file | size | cap | json_tape (Rul stdlib) | simdjson (C++) | simd-json (Rust) | sonic-rs (Rust) | serde_json | cap / json_tape | cap / simdjson |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| twitter.json | 617 KB | 0.753 ✓ | — | 4.864 | 1.609 | 1.302 | 0.237 | — | 0.15× |
| citm_catalog.json | 1687 KB | 0.928 ✓ | — | 4.520 | 1.473 | 1.448 | 0.307 | — | 0.21× |
| canada.json | 2198 KB | 0.428 ✓ | — | 1.311 | 0.649 | 0.993 | 0.262 | — | 0.33× |
| github_events.json | 64 KB | 1.023 ✓ | 0.559 | 5.599 | 1.851 | 1.742 | 0.294 | 1.83× | 0.18× |
| apache_builds.json | 124 KB | 0.734 ✓ | 0.536 | 5.051 | 1.605 | 1.345 | 0.307 | 1.37× | 0.15× |
| instruments.json | 215 KB | 0.629 ✓ | 0.413 | 4.112 | 1.403 | 1.240 | 0.242 | 1.52× | 0.15× |
| numbers.json | 147 KB | 0.520 ✓ | 0.490 | 1.508 | 0.888 | 1.226 | 0.572 | 1.06× | 0.35× |
| random.json | 499 KB | 0.449 ✓ | 0.400 | 2.811 | 0.991 | 1.756 | 0.151 | 1.12× | 0.16× |
| mesh.json | 707 KB | 0.389 ✓ | — | 1.300 | 0.660 | 0.960 | 0.341 | — | 0.30× |
| mesh.pretty.json | 1540 KB | 0.533 ✓ | — | 2.225 | 0.920 | 0.905 | 0.509 | — | 0.24× |
| update-center.json | 521 KB | 0.915 ✓ | — | 3.888 | 1.263 | 2.299 | 0.174 | — | 0.24× |
| twitterescaped.json | 549 KB | 0.711 ✓ | — | 2.871 | 0.974 | 1.757 | 0.213 | — | 0.25× |
| gsoc-2018.json | 3250 KB | 1.645 ✓ | — | 5.276 | 1.786 | 1.928 | 0.745 | — | 0.31× |
| marine_ik.json | 2914 KB | 0.397 ✓ | — | 1.328 | 0.702 | 0.779 | 0.168 | — | 0.30× |
| tree-pretty.json | 34 KB | 0.623 ✓ | 0.374 | 4.175 | 1.496 | 1.337 | 0.244 | 1.67× | 0.15× |
