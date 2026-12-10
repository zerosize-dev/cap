import re,sys
K=0x9E3779B97F4A7C15;MASK=(1<<64)-1
def sim(fn,nent,maxL,ctx,ways=1):
    d=open(fn,'rb').read()+b'\0'*64
    tab=[None]*nent
    keys=hits=0;hb=0;kb=0
    pk=0
    stack=[]
    for m in re.finditer(rb'"((?:[^"\\]|\\.)*)"(:?)|[{\[]|[}\]]',d):
        t=m.group()
        if t in(b'{',b'['): pk=0;continue
        if t in (b'}',b']'):continue
        if not m.group(2): continue
        keys+=1
        ps=m.start()+1; L=len(m.group(1))+2
        kb+=L
        if L>maxL: pk=nent;continue
        v0=int.from_bytes(d[ps:ps+8],'little')
        h=(((v0^(pk*0x1234567)) *K)&MASK)>>57 if ctx else ((v0*K)&MASK)>>57
        h%=nent
        txt=d[ps:ps+L]
        if tab[h]==txt: hits+=1;hb+=L
        else: tab[h]=txt
        pk=h
    return keys,100*hits/keys,100*hb/kb
for f in "twitter citm_catalog github_events apache_builds update-center gsoc-2018 tree-pretty instruments".split():
    fn='../../bench/data/'+f+'.json'
    print(f,[ (n,ctx,round(sim(fn,n,24,ctx)[1],1)) for n in (64,128) for ctx in (0,1)])
