# Benchmark results

cap = `src/cap.rls` (single core, `cap NONE`), after the core, core2, core3 and shapes rounds (layout-predicted number parsing).
cap_par = `src/cap_par.rls`, the multicore `cap_parse_par` export (`cap TASK|DIVERGE|FFI`, up to 4 threads). It uses the default chunk policy with the density gate. Docs under 256 KiB, and string-dense docs, take the sequential parser.

Hardware: Intel Xeon @ 2.30GHz (Ice Lake, 4 vCPU, shared cloud VM), Rul 1.2.0 AOT, rustc release + thin LTO, simdjson 3.x (icelake kernel, -O3 -march=native).
Each cell is the median GB/s over 1 s. ✓ means cap's tape equals serde_json's value for that file (an untimed gate). json_tape caps input at 512 KiB, hence the — entries.

| file | size | cap | cap_par (multicore) | json_tape (Rul stdlib) | simdjson (C++) | simd-json (Rust) | sonic-rs (Rust) | serde_json | cap / json_tape | cap / simdjson | cap_par / simdjson |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| twitter.json | 617 KB | 1.349 ✓ | 1.349 | — | 4.935 | 1.631 | 1.361 | 0.258 | — | 0.27× | 0.27× |
| citm_catalog.json | 1687 KB | 1.918 ✓ | 1.864 | — | 5.071 | 1.526 | 1.389 | 0.287 | — | 0.38× | 0.37× |
| canada.json | 2198 KB | 0.857 ✓ | 1.548 | — | 1.297 | 0.629 | 0.964 | 0.212 | — | 0.66× | 1.19× |
| github_events.json | 64 KB | 1.616 ✓ | 1.496 | 0.567 | 5.710 | 1.954 | 1.820 | 0.292 | 2.85× | 0.28× | 0.26× |
| apache_builds.json | 124 KB | 1.242 ✓ | 1.272 | 0.568 | 5.306 | 1.659 | 1.375 | 0.289 | 2.19× | 0.23× | 0.24× |
| instruments.json | 215 KB | 1.111 ✓ | 1.044 | 0.418 | 4.130 | 1.390 | 1.236 | 0.226 | 2.66× | 0.27× | 0.25× |
| numbers.json | 147 KB | 0.832 ✓ | 0.817 | 0.491 | 1.503 | 0.891 | 1.238 | 0.602 | 1.69× | 0.55× | 0.54× |
| random.json | 499 KB | 0.798 ✓ | 0.803 | 0.421 | 3.094 | 1.068 | 1.881 | 0.144 | 1.90× | 0.26× | 0.26× |
| mesh.json | 707 KB | 0.612 ✓ | 0.794 | — | 1.369 | 0.665 | 0.976 | 0.313 | — | 0.45× | 0.58× |
| mesh.pretty.json | 1540 KB | 0.682 ✓ | 1.187 | — | 2.267 | 0.906 | 0.869 | 0.445 | — | 0.30× | 0.52× |
| update-center.json | 521 KB | 1.390 ✓ | 1.369 | — | 3.818 | 1.192 | 2.235 | 0.150 | — | 0.36× | 0.36× |
| twitterescaped.json | 549 KB | 1.417 ✓ | 1.414 | — | 2.874 | 0.966 | 1.791 | 0.207 | — | 0.49× | 0.49× |
| gsoc-2018.json | 3250 KB | 2.615 ✓ | 2.419 | — | 5.067 | 1.539 | 1.926 | 0.631 | — | 0.52× | 0.48× |
| marine_ik.json | 2914 KB | 0.581 ✓ | 1.255 | — | 1.294 | 0.665 | 0.732 | 0.179 | — | 0.45× | 0.97× |
| tree-pretty.json | 34 KB | 1.026 ✓ | 0.888 | 0.375 | 4.472 | 1.503 | 1.333 | 0.233 | 2.74× | 0.23× | 0.20× |

## cap_parse_par vs simdjson, interleaved

One simdjson run, then one cap_parse_par run, 1 s each, repeated per round (`research/par3/il.sh`). This is the fairest comparison on a shared VM because both see the same host load.

| file | rounds | simdjson GB/s | cap_par GB/s | cap_par wins |
|---|---:|---|---|---:|
| canada.json | 6 | 1.27–1.38 | 1.35–1.55 | 6 / 6 (+1%…+15%) |
| marine_ik.json | 6 | 1.30–1.43 | 1.21–1.38 | 1 / 6 (0.85×…1.06×) |
| mesh.json | 6 | 1.30–1.33 | 0.58–0.81 | 0 / 6 (≈0.6×) |

In an idle window right after a VM restart, the research run measured canada at 1.71–1.79 against simdjson's 1.38–1.49 (+15…25%, 8/8 rounds), and marine_ik won 3 of 8 rounds (`research/par3/NOTES.md`).

mesh cannot win with this design: about 400 µs of thread spawn, copy and teardown is ~45% of its wall time.
