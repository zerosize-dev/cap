import sys,collections
from stats import layouts
def sup(l): return l!=('E',) and (l[1]>0 and l[0]<=4 and l[0]+l[1]<=18 or l[1]==0 and l[0]<=16)
def sim(L,k,pol):
    lst=[None]*k; hits=[0]*k; n=len(L)
    for x in L:
        x=x if sup(x) else None
        if x is None: continue
        if x in lst:
            i=lst.index(x); hits[i]+=1
            if pol=='mtf':
                lst.pop(i); lst.insert(0,x)
            elif pol=='swap0':
                lst[0],lst[i]=lst[i],lst[0]
            elif pol=='swap1':   # move up one position
                if i>0: lst[i-1],lst[i]=lst[i],lst[i-1]
            # pol fifo: no change
        else:
            if pol=='fifo' or pol in('mtf','swap0','swap1'):
                lst.pop(); lst.insert(0,x)
    # expected attempts cost: sum (i+1)*hit_i
    att=sum((i+1)*h for i,h in enumerate(hits))/n
    return sum(hits)/n, att, hits[0]/n
for f in sys.argv[1:]:
    L=layouts(f'/home/user/cap/bench/data/{f}.json')
    if not L: continue
    s=f'{f:13s}'
    for k in (3,4):
        for pol in ('mtf','fifo','swap0','swap1'):
            h,a,h1=sim(L,k,pol); s+=f' {pol}{k}={h:.2f}/{h1:.2f}'
        s+=' | '
    print(s)
