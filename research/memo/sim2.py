import re,sys
K=0x9E3779B97F4A7C15;MASK=(1<<64)-1
def sim(fn,nent,maxL,mode):
    d=open(fn,'rb').read()+b'\0'*64
    tab=[None]*nent; succ={}
    keys=hits=0;kb=hb=0;pk=0
    sh=64-(nent.bit_length()-1)
    for m in re.finditer(rb'"((?:[^"\\]|\\.)*)"(\s*:)?|[{\[]|[}\]]',d):
        t=m.group()
        if t in(b'{',b'['): pk=0;continue
        if t in (b'}',b']'):continue
        if not m.group(2): continue
        keys+=1
        ps=m.start()+1; L=m.end()-ps
        kb+=L
        if L>maxL: pk=nent;continue
        v=int.from_bytes(d[ps:ps+8],'little')
        if mode=='k2': h=(((v&0xffff)*K)&MASK)>>sh
        elif mode=='k2c': h=((((v&0xffff)+pk*0x10001)*K)&MASK)>>sh
        elif mode=='k3': h=(((v&0xffffff)*K)&MASK)>>sh
        elif mode=='k3c': h=((((v&0xffffff)+pk*0x1000001)*K)&MASK)>>sh
        elif mode=='k1c': h=((((v&0xff)+pk*0x101)*K)&MASK)>>sh
        txt=d[ps:ps+L]
        if tab[h]==txt: hits+=1;hb+=L
        else: tab[h]=txt
        pk=h
    return round(100*hits/keys,1)
fs="twitter citm_catalog github_events apache_builds update-center gsoc-2018 tree-pretty instruments".split()
for mode in ('k2','k2c','k3','k3c','k1c'):
  for n in (128,256):
    print(mode,n,[sim('../../bench/data/'+f+'.json',n,24,mode) for f in fs])
