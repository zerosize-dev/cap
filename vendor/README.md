# Vendored toolchain

`vendor/rul` is the Rul compiler (https://github.com/rul-lang/rul, MIT OR Apache-2.0; see
`vendor/rul/LICENSE-MIT`, `vendor/rul/LICENSE-APACHE`, `vendor/rul/NOTICE`), imported from upstream
commit `9902a65` (v1.2.0) without `.git` and `target/`. The pristine import is its own commit; every
change made for cap comes in later commits and is listed below, so it can be offered upstream.

Build: `cargo build --release --manifest-path vendor/rul/Cargo.toml --bin rul`
(the pristine import builds a compiler byte-identical in output to the released `rul 1.2.0`).

## Local changes
(none yet)
