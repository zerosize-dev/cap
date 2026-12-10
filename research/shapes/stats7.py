import sys,collections
from stats import layouts
def sup(l): return l!=('E',) and l[1]>0 and l[0]<=4 and l[0]+l[1]<=18
def sim(L,k):
    lists=collections.defaultdict(lambda:[None]*k); hits=[0]*k; nd=0
    for x in L:
        if x==('E',) or x[1]==0: continue
        nd+=1
        if not sup(x): continue
        lst=lists[x[0]]
        if x in lst:
            i=lst.index(x); hits[i]+=1; lst[0],lst[i]=lst[i],lst[0]
        else:
            lst.pop(); lst.insert(0,x)
    return nd,[h/nd for h in hits]
for f in sys.argv[1:]:
    L=layouts(f'/home/user/cap/bench/data/{f}.json')
    if not L: continue
    s=f'{f:13s}'
    for k in (1,2,3):
        nd,h=sim(L,k); s+=f' k{k}='+'/'.join(f'{x:.2f}' for x in h)+f'={sum(h):.2f}'
    print(s, 'decimals frac=%.2f'%(nd/len(L)))
