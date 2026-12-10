#!/bin/sh
# usage: bench.sh file.rls name [files...]  (builds into out/name, benches 4 number files)
f=$1; n=$2; shift 2
../tools/build.sh out/$n $n $f >/dev/null || exit 1
for d in ${@:-canada mesh marine_ik numbers}; do ../tools/rbench out/$n/lib$n.so cap_parse /home/user/cap/bench/data/$d.json 1; done | awk '{printf "%s %s | ", gensub(/.*\//,"","g",$1), $2} END{print ""}'
