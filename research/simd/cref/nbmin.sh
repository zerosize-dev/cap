#!/bin/bash
# usage: nbmin.sh file variants...   -> min cycles/number over 6 alternating rounds
f=$1; shift; D=/home/user/cap/bench/data
declare -A best
for r in 1 2 3 4 5 6; do for S in "$@"; do x=$(taskset -c 2 ./nb_$S $D/$f.json ../nums_$f.bin | awk '{print $(NF-1)}'); b=${best[$S]:-999}; best[$S]=$(python3 -c "print(min($b,$x))"); done; done
printf "%-14s" $f; for S in "$@"; do printf " %s=%s" $S ${best[$S]}; done; echo
