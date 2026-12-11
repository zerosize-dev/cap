import pickle, numpy as np, sys
rows=pickle.load(open('seq2.pkl','rb'))
names=['ws','dig','q','com','dot','ob','nl','colon','esc','hi']
def nnls(A,y,it=20000):
    n=A.shape[1]; x=np.zeros(n); AtA=A.T@A; Aty=A.T@y
    for _ in range(it):
        for j in range(n):
            if AtA[j,j]>0: x[j]=max(0,(Aty[j]-AtA[j]@x+AtA[j,j]*x[j])/AtA[j,j])
    return x
def run(cols):
    R=rows
    A=np.array([[r[1][c] for c in cols] for r in R],float); y=np.array([r[2] for r in R],float)
    w=1/y; x=nnls(A*w[:,None],y*w)
    print([names[c] for c in cols], np.round(x*16000,1))
    p=A@x
    print('  mean abs rel err %.1f%%'%(100*np.mean(np.abs(p/y-1))))
    for r,pp in zip(R,p): print('  %-28s act %7.0f pred %7.0f  %+.0f%%'%(r[0],r[2],pp,100*(pp/r[2]-1)))
run([0,1,2,3,4,6,7])
run([0,1,2,3,4,6,7,8,9])
