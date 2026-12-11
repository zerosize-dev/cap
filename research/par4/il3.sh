#!/bin/bash
# il3.sh file rounds libA [libB ...] : per round: sjb, then each lib (rbpar, 1 s each); prints GB/s per round and medians
SJ=/tmp/claude-0/s/841364354675/scratchpad/sjb/sjb
D=/home/user/cap/bench/data; f=$1; R=$2; shift 2
for r in $(seq 1 $R); do
 line="sjb $($SJ $D/$f.json 1 | awk '{print $2}')"
 for l in "$@"; do line="$line | $(basename $l .so) $(/home/user/cap/research/par4/rbpar $l cap_parse_par $D/$f.json 1 | awk '{print $2}')"; done
 echo "$line"
done | tee /tmp/claude-0/s/841364354675/scratchpad/il3.$f.txt
awk '{for(i=1;i<=NF;i++) if($i ~ /^[0-9.]+$/){c++; v[c" "(i)]=$i}} END{}' /dev/null
