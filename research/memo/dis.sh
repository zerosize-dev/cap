#!/bin/bash
# dis.sh NAME -> out/NAME.dis and out/NAME.parse.dis (func 12 only)
objdump -d -M intel out/$1/lib$1.so | cut -c1-110 > out/$1.dis
python3 - $1 <<'PY'
import sys,re
n=sys.argv[1]
L=open(f'out/{n}.dis').read().split('\n')
i=next(i for i,l in enumerate(L) if 'cmp    rdi,0xfffff0' in l)
s=i
while 'push   rbx' not in L[s]: s-=1
# end: next 'sub    r14' prologue after i
e=next(j for j in range(i,len(L)) if re.search(r'sub\s+r14,0x',L[j]) and j>i+50)
open(f'out/{n}.parse.dis','w').write('\n'.join(L[s-6:e]))
print(n,'parse insns',e-s)
PY
