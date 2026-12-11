#!/bin/bash
# patt.sh "genopts" files... : prof build, print patch time per worker (us) and tail
n=$RANDOM; python3 mkpar3.py out/pt$n.rls prof=1 $1 && ../tools/build.sh out pt$n out/pt$n.rls >/dev/null 2>&1 || exit 1
shift
for f in "$@"; do
 T=300 ./rbpar out/libpt$n.so cap_parse_par /home/user/cap/bench/data/$f.json 0.3 | awk -v f=$f 'NR==1{g=$2} {v[$1]=$2} END{printf "%-12s %s GB/s patch %d %d %d  copy %d %d %d end %d\n", f, g, v["w1.patched"]-v["w1.gotbase"], v["w2.patched"]-v["w2.gotbase"], v["w3.patched"]-v["w3.gotbase"], v["w1.copiedout"]-v["w1.patched"], v["w2.copiedout"]-v["w2.patched"], v["w3.copiedout"]-v["w3.patched"], v["main.end"]}'
done
rm -f out/pt$n.* out/libpt$n.so out/pt$n.h
