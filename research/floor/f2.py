import sys; from lib import *
NAME=sys.argv[1]; OPT=dict(a.split('=') for a in sys.argv[2:])
N=int(OPT.get('n',8)); GUARD=int(OPT.get('guard',1)); FIX=int(OPT.get('fix',1)); FU=int(OPT.get('fu',4))
f=Fn(0,1)
TAG=1<<60
def qfast(w):
    return f.and_(f.sub(H,f.xor(w,rep(0x22))),H)
def qslow(w):   # exact for non-ASCII bytes
    t=f.xor(f.and_(w,M7),rep(0x22))
    u=f.sub(H,t)
    return f.and_(f.xor(f.or_(u,w),w),H)
def mask_of(start,slow=False):
    acc=None; orw=None
    for k in range(8):
        w=f.load(0,f.add(start,k))
        if not slow and GUARD: orw=w if orw is None else f.or_(orw,w)
        acc=gather(f,(qslow if slow else qfast)(w),acc,k)
    return acc,orw
def block(start,tail):
    M,orw=mask_of(start)
    if GUARD:
        f.set(8,M)
        f.if_(f.mnot(f.eq(f.and_(orw,H),0)))
        M2,_=mask_of(start,True)
        f.set(8,M2)
        f.end()
        M=f.get(8)
    if tail: M=f.and_(M,f.shl(-1,f.get(5)))
    j=f.get(2)
    m=M
    for s in range(N):
        pos,m=tzstep(f,m)
        f.store(2,f.add(j,s),f.add(f.shl(start,3),pos))
    f.if_(f.eq(m,0))
    f.set(2,f.add(j,popcnt(f,M)))
    f.else_()
    f.set(2,f.add(j,N)); f.set(9,m)
    f.block(); f.loop("PROOF_LB")
    r=f.get(9); f.brif(f.eq(r,0),1)
    pos,r2=tzstep(f,r)
    jj=f.get(2)
    f.store(2,jj,f.add(f.shl(start,3),pos))
    f.set(2,f.add(jj,1)); f.set(9,r2)
    f.br(0); f.end(); f.end()
    f.end()
# setup
f.set(1,0); f.set(2,0)
nwt=f.shr(f.add(f.get(0),7),3)
f.set(4,nwt)                                  # total words
f.set(3,f.and_(f.get(0),-64))                 # bytes in full blocks
f.set(5,f.shl(f.sub(f.shl(f.shr(f.get(0),6),3),f.sub(nwt,8)),3)) # shift s (only valid if tail)
f.block(); f.loop("PROOF_LB")
i=f.get(1)
f.brif(f.mnot(f.lt(f.shl(i,3),f.get(3))),1)
block(i,False)
f.set(1,f.add(i,8))
f.br(0)
f.end(); f.end()
# tail block (overlapping window), only if len%64 != 0
f.if_(f.mnot(f.eq(f.and_(f.get(0),63),0)))
block(f.sub(f.get(4),8),True)
f.end()
if FIX:
    # fixup: record k: h=tape[2k], c=tape[2k+1]; h|=TAG ; c=c-h-1
    f.set(1,0); f.set(6,f.shr(f.get(2),1))
    f.block(); f.loop("PROOF_LB")
    k=f.get(1)
    f.brif(f.mnot(f.lt(k,f.get(6))),1)
    t=f.shl(k,1)
    for u in range(FU):
        a=f.add(t,2*u)
        h=f.load(2,a); c=f.load(2,f.add(a,1))
        f.store(2,a,f.or_(h,TAG))
        f.store(2,f.add(a,1),f.sub(f.sub(c,h),1))
    f.set(1,f.add(k,FU))
    f.br(0)
    f.end(); f.end()
f.end(f.get(2),1)
open(NAME+".rls","w").write(module([f],0,sym="fl",data=[dbtab()])[0])
