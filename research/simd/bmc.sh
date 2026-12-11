#!/bin/sh
# bm.sh LIB [files...]: best of 5 rbench runs (GB/s) per file
lib=$1; shift
for f in ${@:-twitter citm_catalog gsoc-2018 canada}; do
  best=$(for i in 1 2 3 4 5; do ../tools/rbench $lib cap_parse ../../bench/data/$f.json 0.3 | awk '{print $2}'; done | sort -g | tail -1)
  printf "%s=%s " $f $best
done; echo
