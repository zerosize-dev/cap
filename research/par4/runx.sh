#!/bin/bash
# exhaustive chunk-size sweep (cmppar_x -x: every forced chunk size 1..len) on tiny layout docs (gen_layout_tests cnt=60 + gen_mixed)
cd /home/user/cap/research/par4
LAY=/tmp/claude-0/s/841364354675/scratchpad/lay
ls $LAY/s4/L_*.json $LAY/m4/*.json > /tmp/claude-0/s/841364354675/scratchpad/xl.txt
split -n l/3 -d /tmp/claude-0/s/841364354675/scratchpad/xl.txt /tmp/claude-0/s/841364354675/scratchpad/xl.part.
for p in /tmp/claude-0/s/841364354675/scratchpad/xl.part.0*; do ( ./cmppar_x out/base/libbase.so out/libfint3.so -x $(cat $p) > $p.out 2>&1 ) & done; wait
cat /tmp/claude-0/s/841364354675/scratchpad/xl.part.0*.out | awk '/^files=/{split($1,a,"=");f+=a[2];split($2,b,"=");r+=b[2];split($3,c,"=");m+=c[2]} /MISMATCH/{print} END{printf "exhaustive: files=%d runs=%d mismatches=%d\n",f,r,m}'
