#!/bin/bash
# cmp.sh file N lib... : best-of-N interleaved, pinned to cpu 2; "sj" = simdjson
f=$1; N=$2; shift 2; declare -A best
for i in $(seq $N); do for l in "$@"; do
  if [ $l = sj ]; then v=$(taskset -c 2 /tmp/claude-0/s/841364354675/scratchpad/sjb/sjb /home/user/cap/bench/data/$f.json 0.2 | grep icelake | awk '{print $8}')
  else v=$(taskset -c 2 /home/user/cap/research/tools/rbench /tmp/claude-0/s/841364354675/scratchpad/cref/lib$l.so fl /home/user/cap/bench/data/$f.json 0.2 | awk '{print $2}'); fi
  best[$l]=$(echo "${best[$l]:-0} $v" | awk '{print ($2>$1)?$2:$1}'); done; done
for l in "$@"; do printf "%s=%s " $l ${best[$l]}; done; echo
