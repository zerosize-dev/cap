#!/bin/bash
# usage: chk.sh NAME -> compare with current src/cap.rls (out/base) on corpus + testsuite + fuzz dirs + adversarial big files
n=$1
C=../core/out
./cmp out/base/libbase.so out/$n/lib$n.so /home/user/cap/bench/data/*.json /home/user/cap/bench/data/small/*.json /home/user/cap/harness/testdata/jsontestsuite/*.json $C/fuzz*/*.json $C/big/*.json out/rnd/*.json out/rnd/tiny/*.json out/rnd/ws/*.json 2>&1 | tail -8
