#!/bin/bash
# runtests3.sh : correctness suite for out/libfin3.so (production) and out/libfint3.so (tiny thresholds -> dynamic bounds run on small docs)
# reference = out/base/libbase.so = current src/cap.rls cap_parse.  Every step prints a 'files= runs= mismatches=' summary (sum over shards).
cd /home/user/cap/research/par4
B=out/base/libbase.so; P=out/libfin3.so; PT=out/libfint3.so
C=../core/out; T=/home/user/cap/harness/testdata/jsontestsuite; S=/home/user/cap/bench/data/small; D=/home/user/cap/bench/data
SP=/tmp/claude-0/s/841364354675/scratchpad; G=$SP/gd; LAY=$SP/lay
NSH=${NSH:-3}
# sh LIB FLAGS -- files... : shard the file list over NSH concurrent cmppar processes, sum the summaries
sh_run() {
  local lib=$1 flags=$2; shift 3
  local tmp=$(mktemp -d); printf '%s\n' "$@" > $tmp/all; split -n l/$NSH -d $tmp/all $tmp/part.
  for p in $tmp/part.*; do ( ./cmppar $B $lib $flags $(cat $p) > $p.out 2>&1 ) & done; wait
  cat $tmp/part.*.out | grep -E "MISMATCH" | head -5
  cat $tmp/part.*.out | awk '/^files=/{split($1,a,"=");f+=a[2];split($2,b,"=");r+=b[2];split($3,c,"=");m+=c[2];split($4,d,"=");po+=d[2];split($5,e,"=");fb+=e[2];split($6,g,"=");sq+=g[2]} END{printf "files=%d runs=%d mismatches=%d par_ok=%d fallback=%d seq=%d\n",f,r,m,po,fb,sq}'
  rm -rf $tmp
}
step() { echo "== ${1} ${2} ${3} ${4} ${5:0:0} [$(( $# - 5 )) args]"; local t0=$(date +%s); "$@"; echo "   ($(( $(date +%s)-t0 ))s)"; }
step sh_run $P "" -- $D/*.json $G/big_nums.json $G/big_obj.json $C/big/*.json
step sh_run $PT "" -- $T/*.json $S/*.json $C/fuzz1/*.json $C/fuzz2/*.json $C/fuzz3/*.json $D/*.json ../core2/out/rnd/*.json $G/a/*.json $G/b/*.json
step sh_run $PT "-s" -- $T/*.json $S/*.json
step sh_run $PT "-s" -- $C/fuzz1/*.json
step sh_run $P "-s -t4999" -- $D/*.json
# number-layout docs (research/shapes/gen_layout_tests.py + gen_mixed.py), large docs: numbers land on chunk boundaries
for s in $LAY/s1 $LAY/s2; do [ -d $s ] && step sh_run $P "" -- $s/L_*.json && step sh_run $P "-s -t1999" -- $s/L_*.json; done
for m in $LAY/m1 $LAY/m2; do [ -d $m ] && step sh_run $P "" -- $m/*.json && step sh_run $P "-s -t1999" -- $m/*.json; done
step sh_run $P "-s" -- $LAY/s1/L_*.json $LAY/m1/*.json
# low-threshold lib on the layout docs (dyn bounds with tiny sample stride), K forced via default policy
step sh_run $PT "" -- $LAY/s1/L_*.json $LAY/m1/*.json
# terminator-variant short docs (one doc per line) through cap_parse vs cap_parse_par? -> cmpmany compares two cap_parse libs; run it on the par lib's sequential entry too
step sh_run $PT "-s -t3" -- $C/fuzz2/*.json
step sh_run $PT "-s -t7" -- $G/a/*.json
echo "== rep x2000"; ./rep $B $P 2000 $D/canada.json $D/marine_ik.json $D/mesh.json $D/mesh.pretty.json | tail -3
echo "== rep x300 (tiny thresholds)"; ./rep $B $PT 300 $D/canada.json $D/marine_ik.json $D/mesh.json $D/mesh.pretty.json $D/citm_catalog.json $D/numbers.json | tail -3
echo "== rep x400 layout docs"; ./rep $B $P 400 $LAY/s1/L_1_15_-1.json $LAY/s1/L_2_12_-1.json $LAY/m1/M_1_15_-1.json $LAY/m1/M_3_12_-1.json | tail -3
echo ALLDONE
