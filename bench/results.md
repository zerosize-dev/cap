| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.781 | 2.94 | -65.7% | +0.0% |
| twitter.json | simd-json tape | 2.275 | 1.01 | +0.0% | +191.3% |
| twitter.json | Rattle tape | 1.604 | 1.43 | -29.5% | +105.4% |
| twitter.json | Rust prototype (same algorithm) | 1.394 | 1.65 | -38.7% | +78.5% |
| canada.json | simd-json DOM | 0.337 | 6.82 | -60.6% | +0.0% |
| canada.json | simd-json tape | 0.856 | 2.69 | +0.0% | +154.0% |
| canada.json | Rattle tape | 0.668 | 3.44 | -22.0% | +98.2% |
| canada.json | Rust prototype (same algorithm) | 0.552 | 4.17 | -35.5% | +63.8% |
| citm_catalog.json | simd-json DOM | 0.663 | 3.47 | -71.5% | +0.0% |
| citm_catalog.json | simd-json tape | 2.323 | 0.99 | +0.0% | +250.4% |
| citm_catalog.json | Rattle tape | 2.071 | 1.11 | -10.8% | +212.4% |
| citm_catalog.json | Rust prototype (same algorithm) | 1.454 | 1.58 | -37.4% | +119.3% |
| logs.ndjson (100 MB) | simd-json DOM | 0.463 | 4.97 | -50.4% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.934 | 2.46 | +0.0% | +101.7% |
| logs.ndjson (100 MB) | Rattle tape | 0.840 | 2.74 | -10.1% | +81.4% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.460 | 1.57 | +56.3% | +215.3% |
| logs.ndjson (100 MB) | Rust prototype (same algorithm) | 0.983 | 2.34 | +5.2% | +112.3% |

TSC rate: 2.299 GHz
