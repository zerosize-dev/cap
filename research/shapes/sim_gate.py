import sys,collections
from stats8 import lays
def sup(l): return l!=('E',) and l[1]>0 and l[0]<=4 and l[0]+l[1]<=18 and l[2]<=2
HIT=290; BASE=450; FAIL=160; UPD=40
def run(dec, gate):
    lst=[None]*3; cost=0; score=4; N=len(dec)
    for x in dec:
        s=sup(x)
        pos=lst.index(x) if (s and x in lst) else -1
        en = (score>=2) if gate else True
        if en:
            if pos==0: cost+=HIT
            elif pos>0: cost+=HIT+FAIL*pos
            else: cost+=BASE+UPD+FAIL*3
        else:
            cost+=BASE + (UPD if s else 0)
        # list update
        if pos>0: lst.insert(0,lst.pop(pos))
        elif pos<0 and s: lst.pop(); lst.insert(0,x)
        # score
        if gate:
            if pos==0: score=min(score+1,7)
            else: score=max(score-2,0)
    return cost/N
for f in sys.argv[1:]:
    L=lays(f'/home/user/cap/bench/data/{f}.json')
    dec=[x for x in L if x!=('E',) and x[1]>0]
    print(f, 'base %d always %.0f gated %.0f'%(BASE,run(dec,False),run(dec,True)))
