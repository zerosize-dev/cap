import sys,collections
from stats8 import lays
def sup(l): return l!=('E',) and l[1]>0 and l[0]<=4 and l[0]+l[1]<=18 and l[2]<=2
def run(L,gate=True):
    lst=[None]*3; score=4; parked=False
    att=hit0=hitj=miss=sup_n=0
    for x in L:
        isdec = x!=('E',) and x[1]>0
        if not isdec:
            parked = True; continue
        if parked: parked=False  # list restored by general path (miss for this decimal)
        en = (score>=2) and not parkedflag if False else None
    return
def run2(L):
    lst=[None]*3; score=4; parked=False
    c=collections.Counter()
    prev_parked=False
    for x in L:
        isdec = x!=('E',) and x[1]>0
        if not isdec:
            parked=True; continue
        s=sup(x)
        en = (not parked) and score>=2
        if en:
            if s and x in lst:
                p=lst.index(x)
                if p==0:
                    c['hit0']+=1; score=min(score+1,7)
                else:
                    c['hit%d'%p]+=1; score=max(score-1,0); lst.insert(0,lst.pop(p))
            else:
                c['miss']+=1
                if s:
                    # general path upd
                    hit1 = lst[0]==x
                    if x in lst: lst.insert(0,lst.pop(lst.index(x)))
                    else: lst.pop(); lst.insert(0,x)
                    score = min(score+1,7) if hit1 else max(score-2,0)
        else:
            c['supp' if not parked else 'parked']+=1
            if s:
                hit1 = lst[0]==x
                if x in lst: lst.insert(0,lst.pop(lst.index(x)))
                else: lst.pop(); lst.insert(0,x)
                score = min(score+1,7) if hit1 else max(score-2,0)
            parked=False
    return c
for f in sys.argv[1:]:
    L=lays(f'/home/user/cap/bench/data/{f}.json')
    dec=sum(1 for x in L if x!=('E',) and x[1]>0)
    print(f, dec, dict(run2(L)))
