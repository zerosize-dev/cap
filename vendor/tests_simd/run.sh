#!/bin/bash
# Differential test of the SIMD/bit-op extensions (vendor/README.md) against a C reference.
set -e
cd "$(dirname "$0")"
R=${RUL:-../rul/target/release/rul}
$R link --shared -o simdops.rl simdops.rls >/dev/null
$R build --shared --header simdops.h -o libsimdops.so simdops.rl >/dev/null
gcc -O1 -o t t.c -L. -lsimdops -Wl,-rpath,"$PWD"
./t
