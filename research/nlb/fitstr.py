import numpy as np, re, sys

def nnls(A,b):
    # simple projected active set via lstsq iteration
    n=A.shape[1]; act=list(range(n))
    while True:
        c=np.zeros(n); sol=np.linalg.lstsq(A[:,act],b,rcond=None)[0]
        if (sol>=0).all():
            c[act]=sol; return c,0
        i=int(np.argmin(sol)); act.pop(i)

rows=[l.split() for l in open('seqtimes.txt')]
X=[];y=[];names=[]
for p,g,us in rows:
    d=open(p,'rb').read()
    a=np.frombuffer(d,dtype=np.uint8)
    q=(a==34).sum(); cm=(a==44).sum(); dt=(a==46).sum(); nl=(a==10).sum()
    ws=((a==32)|(a==10)|(a==9)|(a==13)).sum(); dg=((a>=48)&(a<=57)).sum()
    oth=len(a)-ws-dg-q-cm-dt
    # in-string bytes
    X.append([ws,dg,q,cm,dt,oth,nl]); y.append(float(us)*1000); names.append(p.split('/')[-1])
X=np.array(X,float); y=np.array(y)
print(names)
for cols,lab in (([0,2,3,4,5],'ws q cm dt oth'),([0,2,3,4,5,6],'+nl'),([0,1,2,3,4,5],'+dg')):
    c,res=nnls(X[:,cols],y)
    pred=X[:,cols]@c
    print(lab,np.round(c,3),'relerr',np.round((pred-y)/y,2))
