#!/bin/bash
# usage: chk.sh NAME -> compare with base on corpus + testsuite + fuzz dirs
n=$1
./cmp out/base/libbase.so out/$n/lib$n.so /home/user/cap/bench/data/*.json /home/user/cap/harness/testdata/jsontestsuite/*.json out/fuzz*/*.json out/big/*.json | tail -8
