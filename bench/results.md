| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.664 | 3.16 | -64.0% | +0.0% |
| twitter.json | simd-json tape | 1.845 | 1.14 | +0.0% | +177.9% |
| twitter.json | Rattle tape | 2.421 | 0.87 | +31.2% | +264.6% |
| canada.json | simd-json DOM | 0.282 | 7.44 | -61.2% | +0.0% |
| canada.json | simd-json tape | 0.726 | 2.89 | +0.0% | +157.4% |
| canada.json | Rattle tape | 0.887 | 2.37 | +22.2% | +214.5% |
| citm_catalog.json | simd-json DOM | 0.586 | 3.58 | -69.7% | +0.0% |
| citm_catalog.json | simd-json tape | 1.933 | 1.09 | +0.0% | +229.9% |
| citm_catalog.json | Rattle tape | 1.742 | 1.21 | -9.9% | +197.3% |
| logs.ndjson (100 MB) | simd-json DOM | 0.384 | 5.47 | -50.6% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.777 | 2.70 | +0.0% | +102.3% |
| logs.ndjson (100 MB) | Rattle tape | 0.800 | 2.62 | +3.0% | +108.3% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.555 | 1.35 | +100.1% | +304.9% |

TSC rate: 2.099 GHz
