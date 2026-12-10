import sys,collections,json
def lays(path):
    s=open(path,encoding='utf-8',errors='replace').read(); L=[]
    def rec(x):
        neg=x.startswith('-'); y=x[1:] if neg else x
        if 'e' in y or 'E' in y: L.append(('E',)); return 0
        if '.' in y:
            a,b=y.split('.')
            z=-1
            if a=='0':
                z=len(b)-len(b.lstrip('0'))
            L.append((len(a),len(b),z))
        else: L.append((len(y),0,-1))
        return 0
    json.loads(s,parse_float=rec,parse_int=rec); return L
def sup(l): return l!=('E',) and l[1]>0 and l[0]<=4 and l[0]+l[1]<=18 and l[2]<=2
for f in sys.argv[1:]:
    L=lays(f'/home/user/cap/bench/data/{f}.json')
    dec=[x for x in L if x!=('E',) and x[1]>0]
    c=collections.Counter(dec)
    for k in (1,2,3):
        lists=collections.defaultdict(lambda:[None]*k); hits=[0]*k; unsup=0
        for x in dec:
            if not sup(x): unsup+=1; continue
            lst=lists[x[0]]
            if x in lst:
                i=lst.index(x); hits[i]+=1; lst[0],lst[i]=lst[i],lst[0]
            else: lst.pop(); lst.insert(0,x)
        print(f, 'k',k, [round(h/len(dec),3) for h in hits], 'tot %.3f'%(sum(hits)/len(dec)), 'unsup %.3f'%(unsup/len(dec)), 'dec frac %.2f'%(len(dec)/len(L)))
    print('  top', [(k,round(v/len(dec),3)) for k,v in c.most_common(8)])
