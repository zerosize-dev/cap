# F4a: F3a + backslash-escape correct quotes + non-ASCII/backslash blocks branch to an exact cold path
import sys; from lib import *
import f3 as F3
from f3 import pxor, classify, extract, G, S, MEM
NAME=F3.NAME; OPT=F3.OPT; N=F3.N; COUNTONLY=F3.COUNTONLY
E5=s64(0x5555555555555555); EA=s64(0xaaaaaaaaaaaaaaaa)
def masks4(f,start):
    """exact cold-path masks incl. backslash"""
    mq=ms=mc=mb=None
    for k in range(8):
        w=f.load(0,f.add(start,k))
        q,s,c=classify(f,w,True)
        b=f.and_(f.xor(f.or_(f.sub(H,f.xor(f.and_(w,M7),rep(0x5c))),w),w),H)
        mq=gather(f,q,mq,k); ms=gather(f,s,ms,k); mc=gather(f,c,mc,k); mb=gather(f,b,mb,k)
    return mq,ms,mc,mb
def escaped_quotes(f,MQ,MB,ceslot,tailsh):
    nie = G(f,ceslot) if tailsh is None else f.shl(G(f,ceslot),tailsh)
    bs=f.and_(MB,f.xor(nie,-1))
    follows=f.or_(f.shl(bs,1),nie)
    starts=f.and_(f.and_(bs,E5 ^ -1 if False else EA),f.xor(follows,-1))   # bs & ~0x5555.. & ~follows  (~0x5555.. = 0xAAAA..)
    sm=f.add(starts,bs)
    carry=f.cast(f.cmp("CmpLtU",sm,bs))
    S(f,ceslot,carry)
    inv=f.shl(sm,1)
    esc=f.and_(f.xor(inv,E5),follows)
    return f.and_(MQ,f.xor(esc,-1))
def cold(f,start,jslot,mslot,cislot,ccslot,ceslot,tailsh):
    MQ,MS,MC,MB=masks4(f,start)
    if tailsh is not None:
        lm=f.shl(-1,tailsh); MQ=f.and_(MQ,lm); MS=f.and_(MS,lm); MC=f.and_(MC,lm); MB=f.and_(MB,lm)
    MQ=escaped_quotes(f,MQ,MB,ceslot,tailsh)
    return MQ,MS,MC
def fast_masks(f,start):
    mq=ms=mc=None; orw=None; bsx=None
    for k in range(8):
        w=f.load(0,f.add(start,k))
        q,s,c=classify(f,w,False)
        x=f.sub(H,f.xor(w,rep(0x5c)))
        orw=w if orw is None else f.or_(orw,w)
        bsx=x if bsx is None else f.or_(bsx,x)
        mq=gather(f,q,mq,k); ms=gather(f,s,ms,k); mc=gather(f,c,mc,k)
    return mq,ms,mc,orw,bsx
def post(f,MQ,MS,MC,start,jslot,mslot,cislot,ccslot,tailsh):
    E=F3.events(f,MQ,MS,MC,cislot,ccslot,tailsh)
    if COUNTONLY: S(f,jslot,f.add(G(f,jslot),popcnt(f,E)))
    else: extract(f,E,start,jslot,mslot,N)
SKIP=int(OPT.get('skip',0))
def block(f,start,jslot,mslot,cislot,ccslot,ceslot,tailsh=None):
    if SKIP and tailsh is None:
        orw=None; anyq=None
        for k in range(8):
            w=f.load(0,f.add(start,k))
            x=f.or_(f.sub(H,f.xor(w,rep(0x22))),f.sub(H,f.xor(w,rep(0x5c))))   # quote or backslash present (ASCII block)
            orw=f.or_(w,orw) if orw is not None else w
            anyq=x if anyq is None else f.or_(anyq,x)
        sk=f.or_(f.or_(f.and_(f.or_(orw,anyq),H),f.add(G(f,cislot),1)),G(f,ceslot))
        f.if_(f.mnot(f.eq(sk,0)))
        block2(f,start,jslot,mslot,cislot,ccslot,ceslot,tailsh)
        f.end()
    else: block2(f,start,jslot,mslot,cislot,ccslot,ceslot,tailsh)
def block2(f,start,jslot,mslot,cislot,ccslot,ceslot,tailsh=None):
    # fast path computes masks AND the cold-condition from the same loads; cold path recomputes
    MQ,MS,MC,orw,bsx=fast_masks(f,start)
    cond=f.or_(f.and_(f.or_(orw,bsx),H),G(f,ceslot))
    f.if_(f.eq(cond,0))
    post(f,MQ,MS,MC,start,jslot,mslot,cislot,ccslot,tailsh)
    f.else_()
    MQ2,MS2,MC2=cold(f,start,jslot,mslot,cislot,ccslot,ceslot,tailsh)
    post(f,MQ2,MS2,MC2,start,jslot,mslot,cislot,ccslot,tailsh)
    f.end()
def build():
    J,M,CI,CC,CE=(1,3,4,5,6) if not MEM else ("m18","m19","m16","m17","m20")
    f1=Fn(0,2)
    f1.set(2,0)
    for sl in (CI,CC,CE): S(f1,sl,f1.c(0))
    if MEM: S(f1,J,f1.get(1))
    f1.block(); f1.loop("PROOF_LB")
    i=f1.get(2)
    f1.brif(f1.mnot(f1.lt(f1.shl(i,3),f1.get(0))),1)
    block(f1,i,J,M,CI,CC,CE)
    f1.set(2,f1.add(i,8))
    f1.br(0)
    f1.end(); f1.end()
    f1.store(1,f1.c(0),G(f1,CI)); f1.store(1,f1.c(1),G(f1,CC)); f1.store(1,f1.c(2),G(f1,CE))
    f1.end(G(f1,J),1)
    f2=Fn(1,3)
    f2.set(4,f2.load(1,f2.c(0))); f2.set(5,f2.load(1,f2.c(1))); f2.set(6,f2.load(1,f2.c(2)))
    block(f2,f2.get(0),2,3,4,5,6,tailsh=f2.get(1))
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
