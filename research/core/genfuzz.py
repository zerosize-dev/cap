import random,os,glob,json,sys
random.seed(int(sys.argv[2]) if len(sys.argv)>2 else 1)
out=sys.argv[1]; os.makedirs(out,exist_ok=True)
seeds=[open(f,'rb').read() for f in glob.glob('/home/user/cap/harness/testdata/jsontestsuite/y_*.json')]
for f in ['twitter_api_compact_response','google_maps_api_compact_response','twitter_api_response','repeat']:
    d=open(f'/home/user/cap/bench/data/{f}.json','rb').read(); seeds.append(d[:3000])
chars=b'{}[]",:\\ \t\n\r0123456789.-+eEtrufalsn/\x00\x1f\x7f\x80\xc2\xe2\xed\xf0\xf4\xff'
def gen(d=0):
    r=random.random()
    if d>4 or r<0.3:
        k=random.random()
        if k<0.35:
            s=''.join(random.choice(['a','b','é','日','😀','\\n','\\"','\\\\','\\u00e9','\\ud83d\\ude00',' ','/','x'*random.randint(1,20)]) for _ in range(random.randint(0,12)))
            return '"'+s+'"'
        if k<0.7: return random.choice(['0','-0','1','12345','-9','3.14','1e5','1E-7','123456789012345678901','0.1e+2',str(random.randint(-10**random.randint(1,19),10**random.randint(1,19))),repr(random.random()*10**random.randint(-30,30))])
        return random.choice(['true','false','null'])
    ws=lambda:random.choice(['','',' ','\n','\t ','\r\n  '])
    if r<0.65:
        return '['+(','+ws()).join(ws()+gen(d+1) for _ in range(random.randint(0,6)))+ws()+']'
    return '{'+(','+ws()).join(ws()+'"'+random.choice(['a','key','é日','k\\n','x'*random.randint(0,40)])+'"'+ws()+':'+ws()+gen(d+1) for _ in range(random.randint(0,6)))+ws()+'}'
N=int(sys.argv[3]) if len(sys.argv)>3 else 4000
for i in range(N):
    m=random.random()
    if m<0.35: b=gen().encode()
    else:
        b=bytearray(random.choice(seeds))
        for _ in range(random.randint(1,4)):
            if not b: break
            k=random.random(); p=random.randrange(len(b))
            if k<0.4: b[p]=random.choice(chars)
            elif k<0.6: b.insert(p,random.choice(chars))
            elif k<0.75: del b[p]
            elif k<0.85: b=b[:p]
            else: b[p:p]=random.choice(seeds)[:random.randint(1,50)]
        b=bytes(b)
    if m<0.35 and random.random()<0.3 and b:
        b=bytearray(b); p=random.randrange(len(b)); b[p]=random.choice(chars); b=bytes(b)
    open(f'{out}/f{i:05d}.json','wb').write(b)
