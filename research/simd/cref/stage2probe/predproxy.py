import re,sys,glob,os
tok=re.compile(rb'"(?:[^"\\]|\\.)*"|-?\d[\d.eE+-]*|true|false|null|[\[\]{}]')
def cls(m):
    c=m[0:1]
    return {b'"':0,b'{':1,b'}':2,b'[':3,b']':4,b't':5,b'f':5,b'n':6}.get(c,7)
def proxy(path,H=4,limit=1<<30):
    s=open(path,'rb').read()
    seq=[cls(m.group()) for m in tok.finditer(s)][:limit]
    T={}; h=0; miss=0; mask=(1<<(3*H))-1
    for c in seq:
        if T.get(h)!=c: miss+=1
        T[h]=c; h=((h<<3)|c)&mask
    return len(seq), miss/len(seq)
files=sorted(glob.glob('/home/user/cap/bench/data/*.json'))+sorted(glob.glob('gen/*.json'))
for p in files:
    n,m=proxy(p); n2,m2=proxy(p,limit=4096)
    print('%-34s events %7d  miss(all) %.3f  miss(first4096) %.3f'%(os.path.basename(p),n,m,m2))
