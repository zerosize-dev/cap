#!/bin/sh
# Build a Rul module (or several, linked) into a shared library + C header.
# Usage: tools/build.sh out_dir name file1.rls [file2.rls ...]   -> out_dir/libNAME.so, out_dir/NAME.h
set -e
out=$1; name=$2; shift 2
mkdir -p "$out"
RUL=${RUL:-$(command -v rul || echo "$HOME/.local/bin/rul")}
"$RUL" link --shared -o "$out/$name.rl" "$@"
"$RUL" build --shared --header "$out/$name.h" -o "$out/lib$name.so" "$out/$name.rl"
