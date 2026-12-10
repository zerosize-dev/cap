#!/usr/bin/env python3
# hot.py callgrind.out NAME  -> per-instruction counts joined with out/NAME.dis ; prints annotated listing of hot ranges
import sys,re
cg=open(sys.argv[1]).read().split('\n'); name=sys.argv[2]
lo=int(sys.argv[3],16) if len(sys.argv)>3 else 0; hi=int(sys.argv[4],16) if len(sys.argv)>4 else 1<<40
cnt={}
addr=0; skip=False; inlib=False
for l in cg:
    if l.startswith('ob='): inlib = ('lib'+name in l) or inlib and not l.startswith('ob=(') ; 
    if l.startswith('calls='): skip=True; continue
    m=re.match(r'^(0x[0-9a-f]+|\+\d+|-\d+|\*)\s+(\S+)\s+(\d+)',l)
    if not m: continue
    a=m.group(1)
    if a.startswith('0x'): addr=int(a,16)
    elif a.startswith('+'): addr+=int(a[1:])
    elif a.startswith('-'): addr-=int(a[1:])
    if skip: skip=False; continue
    cnt[addr]=cnt.get(addr,0)+int(m.group(3))
dis={}
for l in open(f'out/{name}.dis'):
    m=re.match(r'\s*([0-9a-f]+):\t([0-9a-f ]+)\t(.*)',l)
    if m: dis[int(m.group(1),16)]=m.group(3)
tot=sum(v for a,v in cnt.items() if a in dis and lo<=a<hi)
print('total',tot)
for a in sorted(dis):
    if lo<=a<hi and a in cnt: print(f'{cnt[a]:9d} {a:x}: {dis[a]}')
