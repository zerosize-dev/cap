# F3a: classification (quote, {[}], scalar start outside strings) + sorted event positions to tape (raw positions, no records)
import sys; from lib import *
NAME=sys.argv[1]; OPT=dict(a.split('=') for a in sys.argv[2:])
SEP=int(OPT.get('sep',0)); N=int(OPT.get('n',8)); GUARD=int(OPT.get('guard',1)); COUNTONLY=int(OPT.get('count',0))
def G(f,s): return f.load(1,f.c(int(s[1:]))) if isinstance(s,str) else f.get(s)
def S(f,s,v):
    if isinstance(s,str): f.store(1,f.c(int(s[1:])),v)
    else: f.set(s,v)
MEM=int(OPT.get('mem',0))
H7=rep(0x1f); K66=rep(0x66); K53=rep(0x53)
def pxor(f,p):
    for s in (1,2,4,8,16,32): p=f.xor(p,f.shl(p,s))
    return p
def classify(f,w,slow,cls=None):
    want=lambda c: cls is None or cls==c
    q=s=c=None
    if slow:
        L=f.and_(w,M7)
        if want(0): q=f.and_(f.xor(f.or_(f.sub(H,f.xor(L,rep(0x22))),w),w),H)
        x=f.add(L,K53) if want(2) else None
    else:
        if want(0): q=f.and_(f.sub(H,f.xor(w,rep(0x22))),H)
        x=f.add(w,K53) if want(2) else None
    if want(1) or want(2):
        s5=f.add(f.and_(w,H7),K66)
    if want(1): s=f.and_(f.and_(s5,f.shl(w,1)),H)
    if want(2): c=f.and_(f.and_(x,f.xor(s5,H)),H)
    return q,s,c
def masks(f,start,slow):
    mq=ms=mc=None; orw=None
    if SEP:
        accs={}
        for cls in range(3):
            acc=None
            for k in range(8):
                w=f.load(0,f.add(start,k))
                q,s,c=classify(f,w,slow,cls)
                acc=gather(f,(q,s,c)[cls],acc,k)
            accs[cls]=acc
        return accs[0],accs[1],accs[2],None
    for k in range(8):
        w=f.load(0,f.add(start,k))
        q,s,c=classify(f,w,slow)
        mq=gather(f,q,mq,k); ms=gather(f,s,ms,k); mc=gather(f,c,mc,k)
    return mq,ms,mc,orw
def events(f,MQ,MS,MC,cislot,ccslot,tailsh=None):
    """returns E (event mask); updates carry locals"""
    if tailsh is not None:
        lowmask=f.shl(-1,tailsh)
        MQ=f.and_(MQ,lowmask); MS=f.and_(MS,lowmask); MC=f.and_(MC,lowmask)
    p=pxor(f,MQ)
    I=f.xor(p,G(f,cislot))
    S(f,cislot,f.sar(I,63))
    nI=f.xor(I,-1)
    SO=f.and_(MS,nI)
    Cs=f.and_(MC,nI)
    if tailsh is None: prev=f.or_(f.shl(Cs,1),G(f,ccslot))
    else: prev=f.or_(f.shl(Cs,1),f.shl(G(f,ccslot),tailsh))
    S(f,ccslot,f.shr(Cs,63))
    st=f.and_(Cs,f.xor(prev,-1))
    return f.or_(f.or_(MQ,SO),st)
def extract(f,E,start,jslot,mslot,N):
    j=G(f,jslot); m=E
    for s in range(N):
        pos,m=tzstep(f,m)
        f.store(2,f.add(j,s),f.add(f.shl(start,3),pos))
    f.if_(f.eq(m,0))
    S(f,jslot,f.add(j,popcnt(f,E)))
    f.else_()
    S(f,jslot,f.add(j,N)); S(f,mslot,m)
    f.block(); f.loop("PROOF_LB")
    r=G(f,mslot); f.brif(f.eq(r,0),1)
    pos,r2=tzstep(f,r)
    jj=G(f,jslot)
    f.store(2,jj,f.add(f.shl(start,3),pos))
    S(f,jslot,f.add(jj,1)); S(f,mslot,r2)
    f.br(0); f.end(); f.end()
    f.end()
SKIP=int(OPT.get('skip',0))
def block(f,start,jslot,mslot,cislot,ccslot,tailsh=None):
    if SKIP and tailsh is None:
        orw=None; anyq=None
        for k in range(8):
            w=f.load(0,f.add(start,k))
            x=f.sub(H,f.xor(w,rep(0x22)))
            orw=f.or_(w,orw) if orw is not None else w
            anyq=x if anyq is None else f.or_(anyq,x)
        sk=f.or_(f.and_(f.or_(orw,anyq),H),f.add(G(f,cislot),1))
        f.if_(f.mnot(f.eq(sk,0)))
        block2(f,start,jslot,mslot,cislot,ccslot,tailsh)
        f.end()
    else: block2(f,start,jslot,mslot,cislot,ccslot,tailsh)
def block2(f,start,jslot,mslot,cislot,ccslot,tailsh=None):
    def go(slow):
        MQ,MS,MC,orw=masks(f,start,slow)
        E=events(f,MQ,MS,MC,cislot,ccslot,tailsh)
        if COUNTONLY: S(f,jslot,f.add(G(f,jslot),popcnt(f,E)))
        else: extract(f,E,start,jslot,mslot,N)
        return orw
    if GUARD:
        # compute fast masks first to get orw: need orw before deciding -> emit structure: orw computed from raw loads
        orw=None
        for k in range(8):
            w=f.load(0,f.add(start,k)); orw=w if orw is None else f.or_(orw,w)
        f.if_(f.eq(f.and_(orw,H),0))
        go(False)
        f.else_()
        go(True)
        f.end()
    else: go(False)
def build():
    # hot: locals 0=lim 1=j 2=i 3=m 4=cI 5=cC ; MEM: j,m,cI,cC live in stack-region slots 16..19
    J,M,CI,CC=(1,3,4,5) if not MEM else ("m18","m19","m16","m17")
    f1=Fn(0,2)
    f1.set(2,0)
    S(f1,CI,f1.c(0)) if MEM else f1.set(4,0)
    S(f1,CC,f1.c(0)) if MEM else f1.set(5,0)
    if MEM: S(f1,J,f1.get(1))
    f1.block(); f1.loop("PROOF_LB")
    i=f1.get(2)
    f1.brif(f1.mnot(f1.lt(f1.shl(i,3),f1.get(0))),1)
    block(f1,i,J,M,CI,CC)
    f1.set(2,f1.add(i,8))
    f1.br(0)
    f1.end(); f1.end()
    f1.store(1,f1.c(0),G(f1,CI)); f1.store(1,f1.c(1),G(f1,CC))
    f1.end(G(f1,J),1)
    f2=Fn(1,3)
    f2.set(4,f2.load(1,f2.c(0))); f2.set(5,f2.load(1,f2.c(1)))
    block(f2,f2.get(0),2,3,4,5,tailsh=f2.get(1))
    f2.end(f2.get(2),1)
    f3=Fn(2,1)
    ln=f3.get(0)
    j=f3.call(0,f3.and_(ln,-64),0)
    f3.set(1,j)
    nwt=f3.shr(f3.add(ln,7),3)
    f3.if_(f3.mnot(f3.eq(f3.and_(ln,63),0)))
    sh=f3.shl(f3.sub(f3.shl(f3.shr(ln,6),3),f3.sub(nwt,8)),3)
    f3.set(1,f3.call(1,f3.sub(nwt,8),sh,f3.get(1)))
    f3.end()
    f3.end(f3.get(1),1)
    return [f1,f2,f3]
if __name__=="__main__":
    fs=build()
    eff={0:[(0,"leased"),(1,"owned"),(2,"owned")],1:[(0,"leased"),(1,"owned"),(2,"owned")]}
    open(NAME+".rls","w").write(module(fs,2,sym="fl",data=[dbtab()],effects=eff)[0])
