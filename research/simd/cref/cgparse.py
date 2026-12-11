import sys, re, collections
# minimal callgrind (--dump-instr=yes) parser: per-instruction Ir for one object
f=open(sys.argv[1]); obj=sys.argv[2]
cur_obj=None; addr=0; counts=collections.Counter(); names={}
in_calls=0
for line in f:
    line=line.rstrip('\n')
    if line.startswith('ob='):
        m=re.match(r'ob=\((\d+)\)(?: (.*))?',line)
        if m:
            if m.group(2): names[m.group(1)]=m.group(2)
            cur_obj=names.get(m.group(1))
        continue
    if line.startswith('cob='):
        m=re.match(r'cob=\((\d+)\)(?: (.*))?',line)
        if m and m.group(2): names[m.group(1)]=m.group(2)
        continue
    if line.startswith('calls='): in_calls=1; continue
    if not line or not (line[0] in '0123456789+-*' or line.startswith('0x')): continue
    parts=line.split()
    a=parts[0]
    if a.startswith('0x'): addr=int(a,16)
    elif a.startswith('+'): addr+=int(a[1:],0) if not a[1:].startswith('0x') else int(a[1:],16)
    elif a.startswith('-'): addr-=int(a[1:],0) if not a[1:].startswith('0x') else int(a[1:],16)
    elif a=='*': pass
    else:
        try: addr=int(a,0)
        except: continue
    if in_calls: in_calls=0; continue
    if cur_obj and obj in cur_obj and len(parts)>2:
        counts[addr]+=int(parts[2])
tot=sum(counts.values())
bins=collections.Counter()
for a,c in counts.items(): bins[a//256*256]+=c
print('total', tot)
for a,c in sorted(bins.items(), key=lambda x:-x[1])[:25]: print(hex(a), c, '%.1f%%'%(100*c/tot))
