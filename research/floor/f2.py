import sys; from lib import *
NAME=sys.argv[1]; OPT=dict(a.split('=') for a in sys.argv[2:])
N=int(OPT.get('n',8)); GUARD=int(OPT.get('guard',1)); FIX=int(OPT.get('fix',1)); FU=int(OPT.get('fu',4))
TAG=1<<60
MEM=int(OPT.get('mem',0)); SKIP=int(OPT.get('skip',0))
def G(f,s): return f.load(1,f.c(int(s[1:]))) if isinstance(s,str) else f.get(s)
def S(f,s,v):
    if isinstance(s,str): f.store(1,f.c(int(s[1:])),v)
    else: f.set(s,v)
def build():
    # ---- fn0: fixup(nq)
    f0=Fn(0,1)
    if FIX:
        f0.set(1,0); f0.set(6,f0.shr(f0.get(0),1))
        f0.block(); f0.loop("PROOF_LB")
        k=f0.get(1)
        f0.brif(f0.mnot(f0.lt(k,f0.get(6))),1)
        t=f0.shl(k,1)
        for u in range(FU):
            a=f0.add(t,2*u)
            h=f0.load(2,a); c=f0.load(2,f0.add(a,1))
            f0.store(2,a,f0.or_(h,TAG))
            f0.store(2,f0.add(a,1),f0.sub(f0.sub(c,h),1))
        f0.set(1,f0.add(k,FU))
        f0.br(0)
        f0.end(); f0.end()
    f0.end(f0.get(0),1)
    # ---- block emitter (shared by hot loop fn1 and tail fn2)
    def qfast(f,w): return f.and_(f.sub(H,f.xor(w,rep(0x22))),H)
    def qslow(f,w):
        t=f.xor(f.and_(w,M7),rep(0x22)); u=f.sub(H,t)
        return f.and_(f.xor(f.or_(u,w),w),H)
    def mask_of(f,start,slow):
        acc=None; orw=None
        for k in range(8):
            w=f.load(0,f.add(start,k))
            if not slow and GUARD: orw=w if orw is None else f.or_(orw,w)
            acc=gather(f,(qslow if slow else qfast)(f,w),acc,k)
        return acc,orw
    def extract(f,M,start,jslot,mslot,tail_mask=None):
        if tail_mask is not None: M=f.and_(M,tail_mask)
        j=G(f,jslot); m=M
        for s in range(N):
            pos,m=tzstep(f,m)
            f.store(2,f.add(j,s),f.add(f.shl(start,3),pos))
        f.if_(f.eq(m,0))
        S(f,jslot,f.add(j,popcnt(f,M)))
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
    def block(f,start,jslot,mslot,tail_mask=None):
        if SKIP and tail_mask is None:
            orw=None; anyq=None
            for k in range(8):
                w=f.load(0,f.add(start,k))
                x=f.sub(H,f.xor(w,rep(0x22)))
                orw=f.or_(w,orw) if orw is not None else w
                anyq=x if anyq is None else f.or_(anyq,x)
            f.if_(f.mnot(f.eq(f.and_(f.or_(orw,anyq),H),0)))
            block2(f,start,jslot,mslot,tail_mask)
            f.end()
        else: block2(f,start,jslot,mslot,tail_mask)
    def block2(f,start,jslot,mslot,tail_mask=None):
        M,orw=mask_of(f,start,False)
        if GUARD:
            f.if_(f.eq(f.and_(orw,H),0))
            extract(f,M,start,jslot,mslot,tail_mask)
            f.else_()
            M2,_=mask_of(f,start,True)
            extract(f,M2,start,jslot,mslot,tail_mask)
            f.end()
        else:
            extract(f,M,start,jslot,mslot,tail_mask)
    # ---- fn1: hot(lim_bytes, j) -> j     locals: 0=lim 1=j 2=i 3=m
    f1=Fn(1,2)
    J,Mm=(1,3) if not MEM else ("m18","m19")
    f1.set(2,0)
    if MEM: S(f1,J,f1.get(1))
    f1.block(); f1.loop("PROOF_LB")
    i=f1.get(2)
    f1.brif(f1.mnot(f1.lt(f1.shl(i,3),f1.get(0))),1)
    block(f1,i,J,Mm)
    f1.set(2,f1.add(i,8))
    f1.br(0)
    f1.end(); f1.end()
    f1.end(G(f1,J),1)
    # ---- fn2: tail(start, shift, j) -> j      locals 0=start 1=shift 2=j 3=m
    f2=Fn(2,3)
    block(f2,f2.get(0),2,3,f2.shl(-1,f2.get(1)))
    f2.end(f2.get(2),1)
    # ---- fn3: entry(len)
    f3=Fn(3,1)
    ln=f3.get(0)
    j=f3.call(1,f3.and_(ln,-64),0)
    f3.set(1,j)
    nwt=f3.shr(f3.add(ln,7),3)
    f3.if_(f3.mnot(f3.eq(f3.and_(ln,63),0)))
    sh=f3.shl(f3.sub(f3.shl(f3.shr(ln,6),3),f3.sub(nwt,8)),3)
    f3.set(1,f3.call(2,f3.sub(nwt,8),sh,f3.get(1)))
    f3.end()
    if FIX: f3.call(0,f3.get(1))
    f3.end(f3.get(1),1)
    return [f0,f1,f2,f3]
fs=build()
eff={0:[(2,"owned")],1:[(0,"leased"),(1,"owned"),(2,"owned")],2:[(0,"leased"),(2,"owned")]}
open(NAME+".rls","w").write(module(fs,3,sym="fl",data=[dbtab()],effects=eff)[0])
