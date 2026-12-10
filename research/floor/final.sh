#!/bin/sh
# builds all final rung variants (generators: f0.py f1.py f2.py f3.py f3b.py f4.py + lib.py/rg.py)
D=/home/user/cap/research/floor
export TZ64=i64
cd $D
python3 f0.py F0
python3 f1.py F1
python3 f2.py F2 n=4
python3 f2.py F2skip n=4 skip=1
python3 f3.py F3cls count=1 mem=1
python3 f3.py F3pos n=4 mem=1
python3 f3b.py F3tape n=4 mem=1
python3 f4.py F4pos n=4 mem=1
python3 f4.py F4posskip n=4 mem=1 skip=1
python3 f3b.py F4tape base=f4 n=4 mem=1
python3 f3b.py F4tapeskip base=f4 n=4 mem=1 skip=1
for n in F0 F1 F2 F2skip F3cls F3pos F3tape F4pos F4posskip F4tape F4tapeskip; do sh ../tools/build.sh $D/out $n $D/$n.rls >/dev/null || echo BUILD FAIL $n; done
