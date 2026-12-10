#!/bin/bash
lib=$1; f=$2; secs=$3; shift 3
cfgs=("$@")
for rep in 1 2 3; do
 for w in "${cfgs[@]}"; do read a b c <<< "$w"; k=$(( (1<<30) | a | (b<<8) | (c<<16) )); echo -n "[$w] "; /home/user/cap/research/par2/rbpar $lib cap_parse_par /home/user/cap/bench/data/$f.json $secs $k | awk '{printf "%s\n", $4}'; done
done
