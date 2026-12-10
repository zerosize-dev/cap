#!/usr/bin/env python3
# blocks.py hotfile -> contributions per basic block (instructions executed), top N
import sys,re
L=[l for l in open(sys.argv[1]).read().split('\n')[1:] if l.strip()]
N=int(sys.argv[2]) if len(sys.argv)>2 else 40
ins=[]
for l in L:
    m=re.match(r'\s*(\d+) ([0-9a-f]+): (.*)',l)
    ins.append((int(m.group(1)),int(m.group(2),16),m.group(3)))
# leaders: after any jump/ret, and jump targets
targets=set()
for c,a,t in ins:
    m=re.search(r'\b(j\w+|jmp)\s+([0-9a-f]+) <',t)
    if m: targets.add(int(m.group(2),16))
blocks=[];cur=[]
for c,a,t in ins:
    if a in targets and cur: blocks.append(cur);cur=[]
    cur.append((c,a,t))
    if re.match(r'(j\w+|ret)',t): blocks.append(cur);cur=[]
if cur: blocks.append(cur)
tot=sum(c for b in blocks for c,a,t in b)
res=sorted(((b[0][0]*len(b),b) for b in blocks),reverse=True)
acc=0
for s,b in res[:N]:
    acc+=s
    print(f'{s:9d} {100*s/tot:5.1f}% cum {100*acc/tot:5.1f}%  x{b[0][0]:6d} len {len(b):3d} @{b[0][1]:x}  {b[0][2][:40]} .. {b[-1][2][:30]}')
