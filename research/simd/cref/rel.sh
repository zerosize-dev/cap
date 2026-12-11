#!/bin/bash
# usage: rel.sh libX [runs]; prints per-file X/SJ and X/S87 (geo over runs) and totals
X=$1; R=${2:-3}
for f in /home/user/cap/bench/data/*.json; do
  for i in $(seq $R); do taskset -c 2 ./cyc $f ./cref/libSJ.so ./cref/libS87.so $X 2>&1 | awk 'NR==1{a=$2} NR==2{b=$2} NR==3{c=$2} END{print c/a, c/b, b/a}'; done | awk -v f=$(basename $f .json) '{x+=log($1);y+=log($2);z+=log($3);n++} END{printf "%-34s %.3f %.3f  s87=%.3f\n",f,exp(x/n),exp(y/n),exp(z/n)}'
done > rel_$(basename $X .so).txt
awk '{x+=log($2);y+=log($3);z+=log(substr($4,5));n++} END{printf "GEO vsSJ %.4f vsS87 %.4f  s87vsSJ %.4f\n",exp(x/n),exp(y/n),exp(z/n)}' rel_$(basename $X .so).txt
