| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.682 | 3.37 | -48.5% | +0.0% |
| twitter.json | simd-json tape | 1.325 | 1.74 | +0.0% | +94.3% |
| twitter.json | Rattle tape | 1.397 | 1.65 | +5.4% | +104.8% |
| canada.json | simd-json DOM | 0.298 | 7.72 | -58.0% | +0.0% |
| canada.json | simd-json tape | 0.709 | 3.24 | +0.0% | +137.9% |
| canada.json | Rattle tape | 0.814 | 2.83 | +14.8% | +173.2% |
| citm_catalog.json | simd-json DOM | 0.626 | 3.67 | -68.6% | +0.0% |
| citm_catalog.json | simd-json tape | 1.991 | 1.16 | +0.0% | +218.1% |
| citm_catalog.json | Rattle tape | 2.257 | 1.02 | +13.4% | +260.5% |
| logs.ndjson (100 MB) | simd-json DOM | 0.368 | 6.25 | -52.1% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.769 | 2.99 | +0.0% | +109.0% |
| logs.ndjson (100 MB) | Rattle tape | 0.878 | 2.62 | +14.2% | +138.6% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.621 | 1.42 | +110.8% | +340.5% |

TSC rate: 2.300 GHz
