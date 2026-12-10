import re,sys
name=sys.argv[1]; f=sys.argv[2]
L=open(f).read().split('\n')
ev=[l for l in L if l.startswith('events:')][0].split()[1:]
cur=0; cnt={}; skip=False
for l in L:
    if l.startswith('calls='): skip=True; continue
    m=re.match(r'^(0x[0-9a-f]+|\+\d+|-\d+|\*)\s+(\S+)\s+(.*)$',l)
    if not m: continue
    a=m.group(1)
    if a.startswith('0x'): cur=int(a,16)
    elif a.startswith('+'): cur+=int(a[1:])
    elif a.startswith('-'): cur-=int(a[1:])
    if skip: skip=False; continue
    vals=m.group(3).split()
    d=dict(zip(ev,map(int,vals)))
    c=cnt.setdefault(cur,[0,0]); c[0]+=d.get('Bcm',0); c[1]+=d.get('Bc',0)
dis={}
for l in open(f'out/{name}.dis'):
    m=re.match(r'\s*([0-9a-f]+):\t([0-9a-f ]+)\t(.*)',l)
    if m: dis[int(m.group(1),16)]=m.group(3)
tot=sum(c[0] for a,c in cnt.items() if a in dis); print('total mispred (valgrind model)',tot)
for a,c in sorted(cnt.items(),key=lambda x:-x[1][0])[:int(sys.argv[3]) if len(sys.argv)>3 else 20]:
    if a in dis: print(c[0],c[1],hex(a),dis[a])
