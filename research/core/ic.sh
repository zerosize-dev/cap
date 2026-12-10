#!/bin/bash
# ic.sh NAME file...  -> instruction counts per function (top 4)
n=$1; shift
for f in "$@"; do
 valgrind --tool=callgrind --callgrind-out-file=/tmp/cg.$$ ./once out/$n/lib$n.so /home/user/cap/bench/data/$f.json >/dev/null 2>&1
 sz=$(stat -c %s /home/user/cap/bench/data/$f.json)
 echo "== $f ($sz B)"; callgrind_annotate /tmp/cg.$$ 2>/dev/null | grep "libv\|lib$n" | head -5 | awk -v sz=$sz '{gsub(",","",$1); printf "   %s instr/B=%.2f %s\n",$1,$1/sz,$3}'
done
