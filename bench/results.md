| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |
|---|---|---:|---:|---:|---:|
| twitter.json | simd-json DOM | 0.695 | 3.02 | -63.0% | +0.0% |
| twitter.json | simd-json tape | 1.877 | 1.12 | +0.0% | +170.1% |
| twitter.json | Rattle tape | 2.370 | 0.89 | +26.3% | +241.0% |
| canada.json | simd-json DOM | 0.288 | 7.29 | -60.1% | +0.0% |
| canada.json | simd-json tape | 0.722 | 2.91 | +0.0% | +150.7% |
| canada.json | Rattle tape | 0.888 | 2.36 | +23.0% | +208.3% |
| citm_catalog.json | simd-json DOM | 0.613 | 3.43 | -68.9% | +0.0% |
| citm_catalog.json | simd-json tape | 1.971 | 1.07 | +0.0% | +221.5% |
| citm_catalog.json | Rattle tape | 2.436 | 0.86 | +23.6% | +297.4% |
| logs.ndjson (100 MB) | simd-json DOM | 0.384 | 5.47 | -49.5% | +0.0% |
| logs.ndjson (100 MB) | simd-json tape | 0.761 | 2.76 | +0.0% | +98.2% |
| logs.ndjson (100 MB) | Rattle tape | 0.801 | 2.62 | +5.3% | +108.6% |
| logs.ndjson (100 MB) | Rattle tape + schema | 1.665 | 1.26 | +118.8% | +333.6% |

TSC rate: 2.100 GHz
