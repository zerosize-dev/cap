import numpy as np, subprocess, sys, os
D='/home/user/cap/bench/data/'; S='/tmp/claude-0/s/841364354675/scratchpad/syn/'
files=[(D+f+'.json') for f in ['canada','marine_ik','mesh','mesh.pretty','numbers','random','citm_catalog','twitter','gsoc-2018','update-center','github_events','instruments','apache_builds','google_maps_api_response']]+[S+f+'.json' for f in ['int1','int3','int5','dec6','dec3','dec15','pairs6','prettyk','strs']]
rows=[]
for fn in files:
    d=np.frombuffer(open(fn,'rb').read(),dtype=np.uint8)
    ws=int(np.sum((d==32)|(d==10)|(d==9)|(d==13))); dg=int(np.sum((d>=48)&(d<=57))); q=int(np.sum(d==34)); cm=int(np.sum(d==44)); dt=int(np.sum(d==46))
    ob=int(np.sum((d==123)|(d==91)|(d==125)|(d==93)))
    best=0
    for _ in range(3):
        out=subprocess.run(['../tools/rbench','out/base/libbase.so','cap_parse',fn,'0.4'],capture_output=True,text=True).stdout.split()
        best=max(best,float(out[1]))
    t_us=len(d)/best/1e3   # GB/s -> us
    rows.append((os.path.basename(fn),[ws,dg,q,cm,dt,ob],t_us)); print(rows[-1][0],best,flush=True)
import pickle; pickle.dump(rows,open('seq.pkl','wb'))
