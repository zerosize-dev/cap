#!/bin/sh
# builds all final rung variants (sources: *.py) and benches them (best of 3 rbench medians) + callgrind instr/byte
D=/home/user/cap/research/floor
export TZ64=i64
cd $D
python3 f0.py F0
python3 f1.py F1
python3 f2.py F2 n=4
python3 f3.py F3pos n=4
python3 f3b.py F3tape n=4
python3 f4.py F4pos n=4
python3 f3b.py F4tape base=f4 n=4
python3 f3.py F3cls count=1
for n in F0 F1 F2 F3pos F3tape F4pos F4tape F3cls; do sh ../tools/build.sh $D/out $n $D/$n.rls >/dev/null || echo BUILD FAIL $n; done
