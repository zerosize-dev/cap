#!/bin/bash
# runtests.sh : correctness suite for out/libfin2.so (production) and out/libfint2.so (tiny thresholds so the dynamic-bounds path runs on small docs)
cd /home/user/cap/research/par2
B=out/libbase_par.so; P=out/libfin2.so; PT=out/libfint2.so
C=../core/out; T=/home/user/cap/harness/testdata/jsontestsuite; S=/home/user/cap/bench/data/small; D=/home/user/cap/bench/data
G=/tmp/claude-0/s/841364354675/scratchpad/gd
run(){ echo "== $*"; ( time "$@" ) 2>&1 | tail -6; }
run ./cmppar $B $P $D/*.json $G/big_nums.json $G/big_obj.json $C/big/*.json
run ./cmppar $B $PT $T/*.json $S/*.json $C/fuzz1/*.json $C/fuzz2/*.json $C/fuzz3/*.json $D/*.json ../core2/out/rnd/*.json $G/a/*.json $G/b/*.json
run ./cmppar $B $PT -s $T/*.json $S/*.json
run ./cmppar $B $PT -s $C/fuzz1/*.json
run ./cmppar $B $PT -s -t3 $C/fuzz2/*.json
run ./cmppar $B $PT -s -t7 $G/a/*.json
run ./cmppar $B $P -s -t4999 $D/*.json
run ./rep $B $P 2000 $D/canada.json $D/marine_ik.json $D/mesh.json $D/mesh.pretty.json
run ./rep $B $PT 300 $D/canada.json $D/marine_ik.json $D/mesh.json $D/mesh.pretty.json $D/citm_catalog.json $D/numbers.json
echo ALLDONE
