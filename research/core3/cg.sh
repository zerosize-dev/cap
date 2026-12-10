#!/bin/bash
# cg.sh NAME file -> inclusive instruction counts per function start address (self)
n=$1; f=$2
valgrind --tool=callgrind --callgrind-out-file=/tmp/cg.$$ ./once out/$n/lib$n.so /home/user/cap/bench/data/$f.json >/dev/null 2>&1
callgrind_annotate /tmp/cg.$$ 2>/dev/null | grep -E "^ *[0-9,]+ .*(\?\?\?:0x)" | head -8
sz=$(stat -L -c %s /home/user/cap/bench/data/$f.json); echo size $sz
