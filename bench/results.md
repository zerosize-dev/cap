| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.864 | 2.66 | -62.3% | +0.0% |
| twitter.json | simd-json tape | 2.291 | 1.00 | +0.0% | +165.2% |
| twitter.json | Rattle tape | 2.406 | 0.96 | +5.0% | +178.5% |
| twitter.json | Rust prototype (same algorithm) | 1.363 | 1.69 | -40.5% | +57.8% |
| canada.json | simd-json DOM | 0.361 | 6.37 | -58.2% | +0.0% |
| canada.json | simd-json tape | 0.863 | 2.66 | +0.0% | +139.1% |
| canada.json | Rattle tape | 0.815 | 2.82 | -5.6% | +125.8% |
| canada.json | Rust prototype (same algorithm) | 0.551 | 4.17 | -36.2% | +52.6% |
| citm_catalog.json | simd-json DOM | 0.659 | 3.49 | -70.5% | +0.0% |
| citm_catalog.json | simd-json tape | 2.231 | 1.03 | +0.0% | +238.5% |
| citm_catalog.json | Rattle tape | 2.497 | 0.92 | +11.9% | +278.9% |
| citm_catalog.json | Rust prototype (same algorithm) | 1.367 | 1.68 | -38.7% | +107.4% |
| logs.ndjson (100 MB) | simd-json DOM | 0.457 | 5.03 | -49.8% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.910 | 2.53 | +0.0% | +99.1% |
| logs.ndjson (100 MB) | Rattle tape | 0.859 | 2.68 | -5.6% | +88.0% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.617 | 1.42 | +77.7% | +253.8% |
| logs.ndjson (100 MB) | Rust prototype (same algorithm) | 0.956 | 2.41 | +5.1% | +109.2% |

TSC rate: 2.300 GHz
