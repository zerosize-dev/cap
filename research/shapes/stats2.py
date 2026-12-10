import sys,collections
from stats import layouts
for f in sys.argv[1:]:
    L=layouts(f'/home/user/cap/bench/data/{f}.json')
    n=len(L)
    if n==0: continue
    c=collections.Counter(L); top=c.most_common(1)[0][0]
    def sim(ctx):
        tab={}; hit=0
        for i in range(n):
            k=ctx(i)
            if tab.get(k)==L[i]: hit+=1
            tab[k]=L[i]
        return hit/n
    r=dict(
     static=c[top]/n,
     o0=sim(lambda i:0),
     o1=sim(lambda i:L[i-1] if i>=1 else None),
     o2=sim(lambda i:(L[i-1],L[i-2]) if i>=2 else None),
     o1b=sim(lambda i:(L[i-1],i&1) if i>=1 else None),
     par=sim(lambda i:i&1),
     o3=sim(lambda i:tuple(L[i-3:i])),
    )
    print(f'{f:14s} n={n:7d}',' '.join(f'{k}={v:.3f}' for k,v in r.items()))
