#!/bin/bash
# bal.sh "genopts" files... : prof build, print end-of-parse skew (us) + main.end per file
n=$RANDOM; python3 mkpar3.py out/bal$n.rls prof=1 $1 && ../tools/build.sh out bal$n out/bal$n.rls >/dev/null 2>&1 || exit 1
shift
for f in "$@"; do
 T=300 ./rbpar out/libbal$n.so cap_parse_par /home/user/cap/bench/data/$f.json 0.3 | awk -v f=$f 'NR==1{g=$2} $1=="main.frag0done"{a=$2} $1=="w1.parsed"{b=$2} $1=="w2.parsed"{c=$2} $1=="w3.parsed"{d=$2} $1=="main.end"{e=$2} $1=="main.go"{go=$2} END{m=a; if(b>m)m=b; if(c>m)m=c; if(d>m)m=d; mn=a; if(b<mn)mn=b; if(c<mn)mn=c; if(d<mn)mn=d; printf "%-12s %s GB/s ends %5d %5d %5d %5d  skew %4d  tail %4d end %5d\n", f, g, a,b,c,d, m-mn, e-m, e}'
done
rm -f out/bal$n.* out/libbal$n.so out/bal$n.h
