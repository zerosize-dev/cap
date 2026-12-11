import subprocess, random, numpy as np, sys, re
D='/home/user/cap/bench/data/'
files=sys.argv[1:] or ['canada','marine_ik','mesh','mesh.pretty','numbers','random','citm_catalog','gsoc-2018','twitter','update-center']
rows=[]
random.seed(5)
for f in files:
    d=np.frombuffer(open(D+f+'.json','rb').read(),dtype=np.uint8); L=len(d)
    ws=np.cumsum((d==32)|(d==10)|(d==9)|(d==13)); dt=np.cumsum(d==46); nl=np.cumsum(d==10); co=np.cumsum(d==58); dg=np.cumsum((d>=48)&(d<=57)); q=np.cumsum(d==34); cm=np.cumsum(d==44)
    def feat(a,b):
        g=lambda c:int(c[b-1]-(c[a-1] if a>0 else 0))
        return [g(ws),g(dg),g(q),g(cm),b-a,g(dt),g(nl),g(co)]
    for it in range(24):
        f1=random.randint(40,110); f2=random.randint(f1+30,f1+75); f3=random.randint(f2+30,min(230,f2+75))
        k=(1<<30)|f1|(f2<<8)|(f3<<16)
        out=subprocess.run(['./rbpar','out/libpp.so','cap_parse_par',D+f+'.json','0.12',str(k)],env={'T':'60'},capture_output=True,text=True).stdout
        if 'mode=1' not in out.split('\n')[0] or 'fb=0/' not in out.split('\n')[0]: print(f,'fallback',f1,f2,f3); continue
        m={}
        for line in out.split('\n')[1:]:
            p=line.split()
            if len(p)>=2: m[p[0]]=float(p[1])
        bnd=[0,L*f1//256,L*f2//256,L*f3//256,L]
        # chunk 0 parse time: frag0done - go ; chunk w: parsed - copied
        t=[m['main.frag0done']-m['main.go']]+[m[f'w{w}.parsed']-m[f'w{w}.copied'] for w in (1,2,3)]
        for i in range(4): rows.append((f,feat(bnd[i],bnd[i+1]),t[i]))
        print(f,f1,f2,f3,[round(x) for x in t],flush=True)
import pickle; pickle.dump(rows,open('calib.pkl','wb'))
