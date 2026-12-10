import json,sys,collections
def layouts(path):
    s=open(path,encoding='utf-8',errors='replace').read()
    L=[]
    def pf(x):
        L.append(lay(x)); return 0.0
    def pi(x):
        L.append(lay(x)); return 0
    def lay(x):
        neg=x.startswith('-'); y=x[1:] if neg else x
        if 'e' in y or 'E' in y: return ('E',)
        if '.' in y:
            a,b=y.split('.'); return (len(a),len(b))
        return (len(y),0)
    try: json.loads(s,parse_float=pf,parse_int=pi)
    except Exception as e: print('err',e)
    return L
if __name__=='__main__':
    for f in sys.argv[1:]:
        L=layouts(f'/home/user/cap/bench/data/{f}.json')
        n=len(L)
        c=collections.Counter(L)
        def rate(k):
            return sum(1 for i in range(k,n) if L[i]==L[i-k])/max(n,1)
        # best of last-1 / last-2: either
        either=sum(1 for i in range(2,n) if L[i]==L[i-1] or L[i]==L[i-2])/max(n,1)
        # 2-entry: predicted = last of {L[i-1],L[i-2]} hmm; topk static
        top=c.most_common(4)
        print(f'{f}: n={n} distinct={len(c)} last1={rate(1):.3f} last2={rate(2):.3f} either={either:.3f} top={[(k,round(v/n,3)) for k,v in top]}')
