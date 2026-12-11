#!/bin/bash
# runtests4.sh P PT [quick]: correctness suite. P = production-threshold lib, PT = tiny-threshold lib (same opts + thr2=300 thr3=600 thr4=1200 sshift=5 mg=16)
cd /home/user/cap/research/par4
B=out/base/libbase.so; P=$1; PT=$2; Q=$3
C=../core/out; T=/home/user/cap/harness/testdata/jsontestsuite; S=/home/user/cap/bench/data/small; D=/home/user/cap/bench/data
SP=/tmp/claude-0/s/841364354675/scratchpad; G=$SP/gd; LAY=$SP/lay
NSH=${NSH:-3}
sh_run() {
  local lib=$1 flags=$2; shift 3
  local tmp=$(mktemp -d); printf '%s\n' "$@" > $tmp/all; split -n l/$NSH -d $tmp/all $tmp/part.
  for p in $tmp/part.*; do ( ./cmppar $B $lib $flags $(cat $p) > $p.out 2>&1 ) & done; wait
  cat $tmp/part.*.out | grep -E "MISMATCH" | head -5
  cat $tmp/part.*.out | awk '/^files=/{split($1,a,"=");f+=a[2];split($2,b,"=");r+=b[2];split($3,c,"=");m+=c[2];split($4,d,"=");po+=d[2];split($5,e,"=");fb+=e[2];split($6,g,"=");sq+=g[2]} END{printf "files=%d runs=%d mismatches=%d par_ok=%d fallback=%d seq=%d\n",f,r,m,po,fb,sq}'
  rm -rf $tmp
}
step() { echo "== ${1} ${2} ${3} ${4} [$(( $# - 5 )) args]"; local t0=$(date +%s); "$@"; echo "   ($(( $(date +%s)-t0 ))s)"; }
step sh_run $P "" -- $D/*.json $G/big_nums.json $G/big_obj.json $C/big/*.json
step sh_run $PT "" -- $T/*.json $S/*.json $C/fuzz1/*.json $C/fuzz2/*.json $C/fuzz3/*.json $D/*.json ../core2/out/rnd/*.json $G/a/*.json $G/b/*.json
step sh_run $PT "-s" -- $T/*.json $S/*.json
step sh_run $PT "-s" -- $C/fuzz1/*.json
step sh_run $P "-s -t4999" -- $D/*.json
if [ -z "$Q" ]; then
for s in $LAY/s1 $LAY/s2; do [ -d $s ] && step sh_run $P "" -- $s/L_*.json && step sh_run $P "-s -t1999" -- $s/L_*.json; done
for m in $LAY/m1 $LAY/m2; do [ -d $m ] && step sh_run $P "" -- $m/*.json && step sh_run $P "-s -t1999" -- $m/*.json; done
step sh_run $P "-s" -- $LAY/s1/L_*.json $LAY/m1/*.json
step sh_run $PT "" -- $LAY/s1/L_*.json $LAY/m1/*.json
step sh_run $PT "-s -t3" -- $C/fuzz2/*.json
step sh_run $PT "-s -t7" -- $G/a/*.json
fi
echo "== rep x500"; ./rep $B $P 500 $D/canada.json $D/marine_ik.json $D/mesh.json $D/mesh.pretty.json | tail -3
echo "== rep x300 (tiny thresholds)"; ./rep $B $PT 300 $D/canada.json $D/marine_ik.json $D/mesh.json $D/mesh.pretty.json $D/citm_catalog.json $D/numbers.json | tail -3
echo ALLDONE
