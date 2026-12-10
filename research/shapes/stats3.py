import sys,collections
from stats import layouts
def sup(l): return l!=('E',) and (l[1]>0 and l[0]<=4 and l[0]+l[1]<=18 or l[1]==0 and l[0]<=16)
for f in sys.argv[1:]:
    L=layouts(f'/home/user/cap/bench/data/{f}.json'); n=len(L)
    if not n: continue
    def pol(maxc):
        p=None;c=0;hit=0
        for x in L:
            if p==x:
                hit+=1; c=min(c+1,maxc)
            else:
                if c>0: c-=1
                if c==0: p=x if sup(x) else None; c=0 if maxc==0 else 0
        return hit/n
    def pol2(maxc):  # 2 candidates: primary sticky, secondary last-seen-distinct
        p=None;q=None;c=0;h1=h2=0
        for x in L:
            if p==x: h1+=1; c=min(c+1,maxc)
            elif q==x: h2+=1; c=max(c-1,0)  # q is hit
            else: c=max(c-1,0)
            if p!=x:
                if c==0 and p!=x:
                    q=p; p=x
                elif x!=q: q=x
        return (h1+h2)/n,h1/n
    print(f'{f:14s} n={n:7d} last={pol(0):.3f} sticky1={pol(1):.3f} sticky2={pol(2):.3f} sticky3={pol(3):.3f} two-cand={pol2(1)[0]:.3f}/{pol2(1)[1]:.3f} supported={sum(sup(x) for x in L)/n:.3f}')
