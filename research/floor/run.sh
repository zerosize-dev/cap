#!/bin/sh
# run.sh NAME : build out/libNAME.so from NAME.rls and bench
N=$1; D=/home/user/cap/research/floor
sh /home/user/cap/research/tools/build.sh $D/out $N $D/$N.rls >/dev/null || exit 1
for f in ${FILES:-twitter citm_catalog gsoc-2018 canada}; do
  printf "%s " $f; $D/../tools/rbench $D/out/lib$N.so fl /home/user/cap/bench/data/$f.json 1 | tail -1
done
