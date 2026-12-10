#!/bin/sh
D=/home/user/cap/research/floor
for r in F0 F1 F2 F2skip F3cls F3pos F3tape F4pos F4posskip F4tape F4tapeskip; do
  printf "%-7s" $r
  for f in twitter citm_catalog gsoc-2018 canada; do
    sz=$(stat -c %s /home/user/cap/bench/data/$f.json)
    ir=$($D/icount.sh $D/out/lib$r.so fl /home/user/cap/bench/data/$f.json)
    printf " %s=%s" $f $(echo "$ir $sz" | awk '{printf "%.2f",$1/$2}')
  done
  echo
done
