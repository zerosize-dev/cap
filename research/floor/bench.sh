#!/bin/sh
D=/home/user/cap/research/floor
for r in F0 F1 F2 F2skip F3cls F3pos F3tape F4pos F4posskip F4tape F4tapeskip; do
  printf "%-7s" $r
  for f in twitter citm_catalog gsoc-2018 canada; do
    best=0
    for t in 1 2 3; do
      v=$($D/../tools/rbench $D/out/lib$r.so fl /home/user/cap/bench/data/$f.json 1 | awk '{print $2}')
      best=$(echo "$v $best" | awk '{print ($1>$2)?$1:$2}')
    done
    printf " %s=%s" $f $best
  done
  echo
done
