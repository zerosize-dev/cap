import itertools
valid = [0x09,0x0a,0x0d,0x20,0x22,0x2b,0x2c,0x2d,0x2e]+list(range(0x30,0x3a))+[0x3a,0x45,0x5b,0x5d,0x61,0x65,0x66,0x6c,0x6e,0x72,0x73,0x74,0x75,0x7b,0x7d]
S = [0x2c,0x3a,0x5b,0x5d,0x7b,0x7d]
Q=0x22
def sepA(pos, negs):
    out=[]
    for m in range(128):
        ps=[b&m for b in pos]; ns=[b&m for b in negs]
        if min(ps)>max(ns): out.append(('ge',m,min(ps)))
        if max(ps)<min(ns): out.append(('lt',m,max(ps)+1))
    return out
def sepB(pos, negs):
    out=[]
    for m in range(128):
        for c in range(128):
            ps=[(b&m)^c for b in pos]; ns=[(b&m)^c for b in negs]
            if min(ps)>max(ns): out.append(('ge',m,c,min(ps)))
            if max(ps)<min(ns): out.append(('lt',m,c,max(ps)+1))
    return out
neg_all=[b for b in valid if b not in S]
# single ',' with quote as dont-care/neg
for name,pos in [(',',[0x2c]),(':',[0x3a]),('{} ',[0x7b,0x7d]),(',:',[0x2c,0x3a]),(',:{}[]',S)]:
    for allowq in (True,False):
        negs=[b for b in neg_all if not(allowq and b==Q)]
        a=sepA(pos,negs); b=sepB(pos,negs) if not a else []
        print(name,'q-dontcare' if allowq else 'q-neg','A:',a[:3],'B:',b[:3])
# pair partitions with form A on both groups
import itertools
best=[]
for r in range(1,6):
    for g1 in itertools.combinations(S,r):
        g2=[b for b in S if b not in g1]
        for allowq in (True,False):
            negs=[b for b in neg_all if not(allowq and b==Q)]
            a1=sepA(list(g1),negs); a2=sepA(g2,negs)
            if a1 and a2: best.append(([hex(x) for x in g1],a1[0],[hex(x) for x in g2],a2[0],allowq))
for x in best[:20]: print(x)
