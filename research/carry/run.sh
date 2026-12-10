#!/bin/sh
# usage: run.sh NAME [files...]   builds NAME.rls -> out/libNAME.so, checks + benches
set -e
N=$1; shift
D=/home/user/cap/research/carry
mkdir -p $D/out
sh /home/user/cap/research/tools/build.sh $D/out $N $D/$N.rls >/dev/null
FILES=${@:-"twitter citm_catalog canada gsoc-2018"}
for f in $FILES; do
  $D/s1check $D/out/lib$N.so s1_index /home/user/cap/bench/data/$f.json | tail -1
done
for f in $FILES; do
  /home/user/cap/research/tools/rbench $D/out/lib$N.so s1_index /home/user/cap/bench/data/$f.json 1
done
