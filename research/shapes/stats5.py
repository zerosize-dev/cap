import sys,collections
from stats import layouts
def sup(l): return l!=('E',) and (l[1]>0 and l[0]<=4 and l[0]+l[1]<=18 or l[1]==0 and l[0]<=16)
def mtf(L,k):
    lst=[]; hits=[0]*k
    for x in L:
        x=x if sup(x) else None
        if x is not None:
            if x in lst:
                i=lst.index(x); hits[i]+=1; lst.pop(i)
            elif len(lst)==k: lst.pop()
            lst.insert(0,x)
    n=len(L); return [h/n for h in hits]
for f in sys.argv[1:]:
    L=layouts(f'/home/user/cap/bench/data/{f}.json')
    if not L: continue
    s=f'{f:13s}'
    for k in (1,2,3,4):
        h=mtf(L,k); s+=f' mtf{k}='+'/'.join(f'{x:.2f}' for x in h)+f'={sum(h):.2f} '
    print(s)
