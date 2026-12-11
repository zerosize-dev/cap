#!/bin/bash
# usage: pw.sh lib... ; pairwise vs SJ, per file ratio, geomean
for l in "$@"; do
  for f in /home/user/cap/bench/data/*.json; do
    r=$(taskset -c 2 ./cyc $f ./cref/libSJ.so $l 2>&1 | tail -1 | grep -o "([0-9.]*)" | tr -d '()'); echo "$(basename $f .json) $r"
  done > pw_$(basename $l .so).txt
  echo "$(basename $l) $(awk '{a+=log($2);n++} END{printf "%.4f",exp(a/n)}' pw_$(basename $l .so).txt)"
done
