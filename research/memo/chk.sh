#!/bin/bash
n=$1
./cmp out/cur/libcur.so out/$n/lib$n.so /home/user/cap/bench/data/*.json /home/user/cap/harness/testdata/jsontestsuite/*.json ../core/out/fuzz*/*.json ../core/out/big/*.json out/adv/*.json 2>&1 | tail -8
