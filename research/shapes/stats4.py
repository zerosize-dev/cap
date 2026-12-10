import sys,collections
from stats import layouts
def sup(l): return l!=('E',) and (l[1]>0 and l[0]<=4 and l[0]+l[1]<=18 or l[1]==0 and l[0]<=16)
def run(L,mode):
    n=len(L); T={}; last=None; last2=None; top={} ; hit1=hit2=0
    cnt=collections.Counter()
    for i,x in enumerate(L):
        x=x if sup(x) else None
        ctx=(last,last2)
        c1=T.get(ctx)
        if mode=='o2+last': c2=last
        elif mode=='o2+top': c2=cnt.most_common(1)[0][0] if cnt else None
        elif mode=='o2+o1': c2=T.get((last,))
        elif mode=='o1+last': c1=T.get((last,)); c2=last
        elif mode=='last+top': c1=last; c2=cnt.most_common(1)[0][0] if cnt else None
        elif mode=='last+last2': c1=last; c2=last2
        elif mode=='o2': c2=None
        elif mode=='last': c1=last; c2=None
        if x is not None and c1==x: hit1+=1
        elif x is not None and c2==x and c2!=c1: hit2+=1
        T[ctx]=x; T[(last,)]=x
        if x is not None: cnt[x]+=1
        last2=last; last=x
    return (hit1/n,hit2/n)
for f in sys.argv[1:]:
    L=layouts(f'/home/user/cap/bench/data/{f}.json')
    if not L: continue
    s=f'{f:13s}'
    for m in ['last','o2','last+last2','last+top','o2+last','o2+top','o1+last']:
        a,b=run(L,m); s+=f' {m}={a:.2f}/{a+b:.2f}'
    print(s)
