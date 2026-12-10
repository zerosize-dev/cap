import re,collections,sys,bisect
cnt=collections.Counter(); cur=0; incall=False
for l in open(sys.argv[1]):
    l=l.rstrip()
    if l.startswith('calls='): incall=True; continue
    m=re.match(r'^(0x[0-9a-f]+|\+\d+|-\d+|\*) (\d+) (\d+)$',l)
    if m:
        a=m.group(1)
        if a.startswith('0x'): cur=int(a,16)
        elif a.startswith('+'): cur+=int(a[1:])
        elif a.startswith('-'): cur-=int(a[1:])
        if incall: incall=False; continue
        cnt[cur]+=int(m.group(3))
starts=sorted(set(int(x,16) for x in sys.argv[2].split(',')))
b=collections.Counter()
for a,c in cnt.items():
    if a<0x1000: continue
    i=bisect.bisect_right(starts,a)-1
    b[hex(starts[i]) if i>=0 else 'pre']+=c
tot=sum(b.values())
for k,v in sorted(b.items(), key=lambda x:-x[1]): print(k,v, "%.1f"%(v/float(sys.argv[3])))
