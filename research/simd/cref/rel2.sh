#!/bin/bash
# usage: rel2.sh R lib...; per-file geo ratio of each lib vs S87 (same process), and vs SJ
R=$1; shift; N=$#
for f in /home/user/cap/bench/data/*.json; do
  for i in $(seq $R); do taskset -c 2 ./cyc $f ./cref/libSJ.so ./cref/libS87.so "$@" 2>&1 | awk '{v[NR]=$2} END{for(k=3;k<=NR;k++) printf "%f %f ", v[k]/v[2], v[k]/v[1]; printf "%f\n", v[2]/v[1]}'; done | awk -v f=$(basename $f .json) '{for(k=1;k<=NF;k++) a[k]+=log($k); n++; nf=NF} END{printf "%-34s",f; for(k=1;k<=nf;k++) printf " %.3f",exp(a[k]/n); print ""}'
done > rel2.txt
awk '{for(k=2;k<=NF;k++) a[k]+=log($k); n++; nf=NF} END{printf "GEO"; for(k=2;k<=nf;k++) printf " %.4f",exp(a[k]/n); print "  (pairs: vsS87 vsSJ per lib, last = S87 vsSJ)"}' rel2.txt
