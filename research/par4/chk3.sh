#!/bin/bash
# chk3.sh : cap_parse of the par3 module (func 12 with the predictor moved to stack[1600]) vs current src/cap.rls, plus per-layout terminator docs (cmpmany)
cd /home/user/cap/research/par4
C=../core/out; R=../core3/out/rnd; LAY=/tmp/claude-0/s/841364354675/scratchpad/lay
./cmp out/base/libbase.so out/libfin3.so /home/user/cap/bench/data/*.json /home/user/cap/bench/data/small/*.json /home/user/cap/harness/testdata/jsontestsuite/*.json $C/fuzz*/*.json $C/big/*.json $R/*.json $R/tiny/*.json $R/ws/*.json $LAY/s1/L_*.json $LAY/m1/*.json 2>&1 | tail -3
./cmpmany out/base/libbase.so out/libfin3.so $LAY/s1/T_*.txt.json $LAY/s3/T_*.txt.json 2>&1 | tail -3
