#!/bin/sh
# icount.sh LIB SYM FILE -> instructions per call (callgrind, reps 1 vs 3 difference)
D=/home/user/cap/research/floor
for r in 1 3; do
  valgrind --tool=callgrind --callgrind-out-file=/tmp/claude-0/s/841364354675/scratchpad/cg.$$.out $D/ib $1 $2 $3 $r >/dev/null 2>/tmp/claude-0/s/841364354675/scratchpad/cg.err
  grep -h "^summary\|^totals" /tmp/claude-0/s/841364354675/scratchpad/cg.$$.out | tail -1 | awk '{print $2}' > /tmp/claude-0/s/841364354675/scratchpad/cg.$r
done
a=$(cat /tmp/claude-0/s/841364354675/scratchpad/cg.1); b=$(cat /tmp/claude-0/s/841364354675/scratchpad/cg.3)
echo "$(( (b-a)/2 ))"
