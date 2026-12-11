#!/bin/bash
# bal.sh "genopts" files... : prof build, print end-of-parse / copy-out times per file (us), medians over 300 runs
n=$RANDOM; python3 mkpar3.py out/bal$n.rls prof=1 $1 && ../tools/build.sh out bal$n out/bal$n.rls >/dev/null 2>&1 || exit 1
shift
for f in "$@"; do
 T=300 ./rbpar out/libbal$n.so cap_parse_par /home/user/cap/bench/data/$f.json 0.3 | awk -v f=$f 'NR==1{g=$2} {v[$1]=$2} END{K=(v["w3.parsed"]>0 && v["w3.parsed"]<1e7)?4:3; printf "%-11s %s GB/s parse-end m%5d w %5d %5d %5d | copied-out %5d %5d %5d | done2 %5d end %5d\n", f, g, v["main.frag0done"], v["w1.parsed"],v["w2.parsed"],(K==4?v["w3.parsed"]:0), v["w1.copiedout"],v["w2.copiedout"],(K==4?v["w3.copiedout"]:0), v["main.done2"], v["main.end"]}'
done
rm -f out/bal$n.* out/libbal$n.so out/bal$n.h
