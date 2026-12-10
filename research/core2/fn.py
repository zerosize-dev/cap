#!/usr/bin/env python3
# fn.py NAME file : per-function self instruction counts (callgrind) mapped to function start addresses
import sys,re,subprocess,bisect,collections
n,f=sys.argv[1],sys.argv[2]
subprocess.run(f'valgrind --tool=callgrind --dump-instr=yes --callgrind-out-file=/tmp/cg.fn ./once out/{n}/lib{n}.so /home/user/cap/bench/data/{f}.json >/dev/null 2>&1',shell=True)
dis=subprocess.run(f'objdump -d -M intel out/{n}/lib{n}.so',shell=True,capture_output=True,text=True).stdout.split('\n')
starts=[]
for l in dis:
    m=re.match(r'\s*([0-9a-f]+):.*sub    r14,0x',l)
    if m: starts.append(int(m.group(1),16))
names={}
cnt=collections.Counter(); cur=0; incall=False
for l in open('/tmp/cg.fn'):
    l=l.rstrip()
    if l.startswith('calls='): incall=True; continue
    m=re.match(r'^(0x[0-9a-f]+|\+\d+|-\d+|\*) (\S+) (\d+)$',l)
    if m:
        a=m.group(1)
        if a.startswith('0x'): cur=int(a,16)
        elif a.startswith('+'): cur+=int(a[1:])
        elif a.startswith('-'): cur-=int(a[1:])
        if incall: incall=False; continue
        cnt[cur]+=int(m.group(3))
b=collections.Counter()
for a,c in cnt.items():
    if a<0x1000 or a>starts[-1]+0x20000: continue
    i=bisect.bisect_right(starts,a)-1
    b[i]+=c
import os
sz=os.path.getsize(f'/home/user/cap/bench/data/{f}.json')
tot=sum(b.values())
print(f'{f}: total {tot} ({tot/sz:.2f}/B)  funcs by start index (func id order):')
for i,c in sorted(b.items(),key=lambda x:-x[1])[:7]:
    print(f'   fn#{i} @{starts[i]:x}  {c}  {c/sz:.2f}/B')
