import numpy as np, sys
D='/home/user/cap/bench/data/'
def counts(d, sshift=11):
    n=(len(d)>>sshift)+1
    out=[]
    for i in range(n):
        off=i<<sshift
        w=d[off:off+8]
        if len(w)<8: w=np.concatenate([w,np.zeros(8-len(w),np.uint8)])
        ws=int(np.sum((w==32)|(w==10)|(w==9)|(w==13)))  # model counts bytes <=0x20 pattern: (t|w)&H ... approx: bytes<0x21? 
        dg=int(np.sum((w>=48)&(w<=57))); q=int(np.sum(w==34)); cm=int(np.sum(w==44)); dt=int(np.sum(w==46))
        out.append((ws,dg,q,cm,dt))
    return np.array(out)
def bounds(c, cost, L, K, ovh=60, beta=5, sshift=11, mg=16384):
    per=(c*np.array(cost)).sum(1)*(1<<(sshift-3))
    cum=np.cumsum(per).astype(float)
    OV=ovh*16000
    tot=cum[-1]; b1=0
    n=len(cum)
    def inv(target,usebeta):
        arr=cum+(np.arange(1,n+1)<<sshift)*beta*usebeta
        return int(np.searchsorted(arr,target,side='left'))
    for it in range(3):
        T=(tot+(L-b1)*beta+(K-1)*OV)/K
        b1=inv(T,0)<<sshift
    bs=[b1]; x=T+b1*beta
    for j in range(2,K):
        x=x+(T-OV); bs.append(inv(x,1)<<sshift)
    return [0]+bs+[L], per, cum
if __name__=='__main__':
    f=sys.argv[1]; K=int(sys.argv[2]) if len(sys.argv)>2 else 4
    d=np.frombuffer(open(D+f+'.json','rb').read(),dtype=np.uint8)
    c=counts(d); cost=[19,22,52,156,0]
    bs,per,cum=bounds(c,cost,len(d),K)
    print(f,'bounds',bs,[round(b/len(d),3) for b in bs])
    for i in range(K):
        a,b=bs[i]>>11,bs[i+1]>>11
        print(i, 'bytes',bs[i+1]-bs[i],'pred',per[a:b].sum()/16000,'counts',c[a:b].sum(0)*256)
