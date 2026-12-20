#!/bin/bash
# Builds the CLI with the bootstrap's stage-1 compiler (no proofs, baseline code), reusing the standard
# library objects that stage 2 compiled. Only for early testing while the full compiler is being built.
set -euo pipefail
R=${RATTLE:-/tmp/claude-0/s/297781780254/scratchpad/rattle/rattle}
C=$R/build/stage1/bootstrap
S2=$R/build/stage2
OUT=${OUT:-/tmp/claude-0/s/297781780254/scratchpad/s1build}
J=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT"
LIB="--library-crates core,os,access,heap,global,alloc,std"
iface() { for d in "$@"; do echo --interface "$S2/$d.interface" --codegen-interface "$S2/$d.codegen-interface"; done; }
mine() { for d in "$@"; do echo --interface "$OUT/$d.interface" --codegen-interface "$OUT/$d.codegen-interface"; done; }
for step in interface codegen-interface; do
  $C $step $LIB --crate-name json --output "$OUT/json.$step" $(iface core std) "$J/json/src/lib.rt"
done
$C object $LIB --crate-name json --output "$OUT/json.object" --baseline $(iface core std) "$J/json/src/lib.rt"
$C object $LIB --crate-name json_cli --output "$OUT/json_cli.object" --baseline $(iface core std) $(mine json) "$J/cli/src/main.rt"
$C link $LIB --crate-name json_cli --output "$OUT/json_cli" --unproved \
  $S2/{core,os,access,global,alloc,heap,std}.object "$OUT/json.object" "$OUT/json_cli.object"
chmod +x "$OUT/json_cli"
echo "built $OUT/json_cli"
