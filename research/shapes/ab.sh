#!/bin/bash
A=$1; B=$2; shift 2
echo "load: $(cut -d' ' -f1-3 /proc/loadavg)"
for f in "$@"; do
 for r in 1 2 3 4 5; do
  a=$(../tools/rbench out/$A/lib$A.so cap_parse /home/user/cap/bench/data/$f.json 1 | awk '{print $2}')
  b=$(../tools/rbench out/$B/lib$B.so cap_parse /home/user/cap/bench/data/$f.json 1 | awk '{print $2}')
  echo "$a $b"
 done | python3 -c "
import sys,statistics as s
r=[l.split() for l in sys.stdin]
a=s.median(float(x[0]) for x in r);b=s.median(float(x[1]) for x in r)
print('%-14s %.3f %.3f (%+.1f%%)'%('$f',a,b,(b/a-1)*100))"
done
echo "load: $(cut -d' ' -f1-3 /proc/loadavg)"
