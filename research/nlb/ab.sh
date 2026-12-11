#!/bin/bash
# ab.sh file "a b c" rounds libA libB [libC...] : interleaved A/B, prints per-lib median and min of per-round medians (us)
f=$1; read a b c <<< "$2"; r=$3; shift 3; libs=("$@")
k=0; [ "$a" != "0" ] && k=$(( (1<<30) | a | (b<<8) | (c<<16) ))
declare -A res
for i in $(seq 1 $r); do for l in "${libs[@]}"; do
 v=$(/home/user/cap/research/par3/rbpar $l cap_parse_par /home/user/cap/bench/data/$f.json 0.4 $k | awk '{print $4}'); res[$l]="${res[$l]} $v"; done; done
for l in "${libs[@]}"; do echo "$l: $(echo ${res[$l]} | tr ' ' '\n' | sort -n | awk '{a[NR]=$1} END{printf "med %.0f min %.0f max %.0f", a[int((NR+1)/2)], a[1], a[NR]}')"; done
