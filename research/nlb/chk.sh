#!/bin/bash
# usage: chk.sh NAME -> compare with current src/cap.rls (out/base) on corpus + testsuite + fuzz dirs + adversarial big files
n=$1
C=../core/out; R=../core3/out/rnd
./cmp out/base/libbase.so out/$n/lib$n.so /home/user/cap/bench/data/*.json /home/user/cap/bench/data/small/*.json /home/user/cap/harness/testdata/jsontestsuite/*.json $C/fuzz*/*.json $C/big/*.json $R/*.json $R/tiny/*.json $R/ws/*.json 2>&1 | tail -8
