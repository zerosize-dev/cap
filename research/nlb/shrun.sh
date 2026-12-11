#!/bin/bash
# shrun.sh BASE LIB "flags" files... : shard over NSH cmppar procs, sum summaries
cd /home/user/cap/research/nlb
B=$1; lib=$2; flags=$3; shift 3
NSH=${NSH:-3}
tmp=$(mktemp -d); printf '%s\n' "$@" > $tmp/all; split -n l/$NSH -d $tmp/all $tmp/part.
for p in $tmp/part.*; do ( ./cmppar $B $lib $flags $(cat $p) > $p.out 2>&1 ) & done; wait
cat $tmp/part.*.out | grep -E "MISMATCH" | head -5
cat $tmp/part.*.out | awk '/^files=/{split($1,a,"=");f+=a[2];split($2,b,"=");r+=b[2];split($3,c,"=");m+=c[2];split($4,d,"=");po+=d[2];split($5,e,"=");fb+=e[2];split($6,g,"=");sq+=g[2]} END{printf "files=%d runs=%d mismatches=%d par_ok=%d fallback=%d seq=%d\n",f,r,m,po,fb,sq}'
rm -rf $tmp
