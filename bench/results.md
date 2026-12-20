| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.692 | 3.32 | -64.6% | +0.0% |
| twitter.json | simd-json tape | 1.955 | 1.18 | +0.0% | +182.5% |
| twitter.json | Rattle tape | 2.390 | 0.96 | +22.3% | +245.4% |
| canada.json | simd-json DOM | 0.313 | 7.35 | -61.6% | +0.0% |
| canada.json | simd-json tape | 0.816 | 2.82 | +0.0% | +160.7% |
| canada.json | Rattle tape | 0.821 | 2.80 | +0.6% | +162.3% |
| citm_catalog.json | simd-json DOM | 0.569 | 4.04 | -76.2% | +0.0% |
| citm_catalog.json | simd-json tape | 2.393 | 0.96 | +0.0% | +320.6% |
| citm_catalog.json | Rattle tape | 2.459 | 0.94 | +2.8% | +332.2% |
| logs.ndjson (100 MB) | simd-json DOM | 0.449 | 5.12 | -46.3% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.836 | 2.75 | +0.0% | +86.2% |
| logs.ndjson (100 MB) | Rattle tape | 0.898 | 2.56 | +7.4% | +100.0% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.455 | 1.58 | +74.0% | +224.1% |

TSC rate: 2.299 GHz
