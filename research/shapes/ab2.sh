#!/bin/bash
# ab2.sh "A B C ..." files...   interleaved runs of variants, median of 5
V=$1; shift
echo "load: $(cut -d' ' -f1-3 /proc/loadavg)   variants: $V"
for f in "$@"; do
 for r in 1 2 3 4 5; do
  for n in $V; do
   echo -n "$(../tools/rbench out/$n/lib$n.so cap_parse $( [ -f $f.json ] && echo $f.json || echo /home/user/cap/bench/data/$f.json ) 1 | awk '{print $2}') "
  done; echo
 done | python3 -c "
import sys,statistics as s
r=[l.split() for l in sys.stdin]
names='$V'.split()
cols=[[float(x[i]) for x in r] for i in range(len(names))]
med=[s.median(c) for c in cols]
print('%-16s'%'$f',' '.join('%s=%.3f'%(n,m) for n,m in zip(names,med)),' ',' '.join('%+.1f%%'%((m/med[0]-1)*100) for m in med[1:]))"
done
