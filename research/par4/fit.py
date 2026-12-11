import pickle, numpy as np, sys
rows=pickle.load(open('calib.pkl','rb'))
use_dot = int(sys.argv[1]) if len(sys.argv)>1 else 1
def nnls(A,y,it=5000):
    n=A.shape[1]; x=np.zeros(n); 
    # simple projected coordinate descent
    AtA=A.T@A; Aty=A.T@y
    for _ in range(it):
        for j in range(n):
            x[j]=max(0,(Aty[j]-AtA[j]@x+AtA[j,j]*x[j])/AtA[j,j])
    return x
cols=[0,1,2,3] + ([5] if use_dot else [])
A=np.array([[r[1][c] for c in cols] for r in rows],float); y=np.array([r[2] for r in rows],float)
w=1/np.maximum(y,100)  # relative error weighting
x=nnls(A*w[:,None],y*w)
print('units (ws dig q com dot):',np.round(x*16000,1))
pred=A@x
for f in sorted(set(r[0] for r in rows)):
    idx=[i for i,r in enumerate(rows) if r[0]==f]
    print(f,'mean rel err %.1f%%'%(100*np.mean(np.abs(pred[idx]-y[idx])/y[idx])))
