import pickle, numpy as np, sys
rows=pickle.load(open('calib.pkl','rb'))
names=['ws','dig','q','com','len','dot','nl','colon']
def nnls(A,y,it=20000):
    n=A.shape[1]; x=np.zeros(n); AtA=A.T@A; Aty=A.T@y
    for _ in range(it):
        for j in range(n):
            if AtA[j,j]>0: x[j]=max(0,(Aty[j]-AtA[j]@x+AtA[j,j]*x[j])/AtA[j,j])
    return x
def run(cols, files=None, show=False):
    R=[r for r in rows if (files is None or r[0] in files)]
    A=np.array([[r[1][c] for c in cols] for r in R],float); y=np.array([r[2] for r in R],float)
    w=1/y; x=nnls(A*w[:,None],y*w)
    p=A@x
    print([names[c] for c in cols], np.round(x*16000,1), 'err %.1f%%'%(100*np.mean(np.abs(p/y-1))))
    for f in sorted(set(r[0] for r in R)):
        idx=[i for i,r in enumerate(R) if r[0]==f]
        print('   %-12s err %.1f%% bias %+.1f%%'%(f,100*np.mean(np.abs(p[idx]/y[idx]-1)),100*np.mean(p[idx]/y[idx]-1)))
run([0,1,2,3,5,6,7])
run([0,2,3,5,6,7])
run([0,2,3,5,7])
run([2,3,5,6,7])
