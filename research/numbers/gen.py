#!/usr/bin/env python3
# Generates func 12 (num_run) for the Rul IR + data segments, and patches cap.rls.
import struct, math, sys, re

MAGIC = 2175216119781798973
M64 = (1<<64)-1
def s64(v):
    v &= M64
    return v-(1<<64) if v>>63 else v

CDPROOF={}
class G:
    def __init__(s, pfx):
        s.pfx=pfx; s.i=0; s.body=[]; s.consts={}; s.scopes=[]
    def e(s, op, lane, **kw):
        name='%s%d'%(s.pfx,s.i); s.i+=1
        a=' '.join('%s=%s'%(k,v) for k,v in kw.items())
        s.body.append('node $%s = %s %s %s'%(name,op,lane,a))
        return '$'+name
    def C(s,v):
        v=s64(v)
        if v not in s.consts:
            s.consts[v]='$%sk%d'%(s.pfx,len(s.consts))
        return s.consts[v]
    def I(s,op,a,b): return s.e(op,'i64x1',a=a,b=b)
    def add(s,a,b): return s.I('Add',a,b if isinstance(b,str) else s.C(b))
    def sub(s,a,b): return s.I('Sub',a if isinstance(a,str) else s.C(a),b if isinstance(b,str) else s.C(b))
    def mul(s,a,b): return s.I('Mul',a,b if isinstance(b,str) else s.C(b))
    def and_(s,a,b): return s.I('BitAnd',a,b if isinstance(b,str) else s.C(b))
    def or_(s,a,b): return s.I('BitOr',a,b if isinstance(b,str) else s.C(b))
    def xor(s,a,b): return s.I('BitXor',a,b if isinstance(b,str) else s.C(b))
    def shl(s,a,b): return s.I('Shl',a,b if isinstance(b,str) else s.C(b))
    def shr(s,a,b): return s.I('ShrU',a,b if isinstance(b,str) else s.C(b))
    def m(s,op,a,b): return s.e(op,'maskx1',a=a if isinstance(a,str) else s.C(a),b=b if isinstance(b,str) else s.C(b))
    def eq(s,a,b): return s.m('CmpEq',a,b)
    def lt(s,a,b): return s.m('CmpLt',a,b)
    def ltu(s,a,b): return s.m('CmpLtU',a,b)
    def gt(s,a,b): return s.m('CmpGt',a,b)
    def mnot(s,a): return s.e('MaskNot','maskx1',a=a,b=0)
    def mand(s,a,b): return s.e('MaskAnd','maskx1',a=a,b=b)
    def mor(s,a,b): return s.e('MaskOr','maskx1',a=a,b=b)
    def tint(s,m): return s.e('Cast','i64x1',a=m,b=0)
    def lg(s,k): return s.e('LocalGet','i64x1',a=k,b=0)
    def ls(s,k,v): return s.e('LocalSet','i64x1',a=k,b=v if isinstance(v,str) else s.C(v))
    def rl(s,slot,idx): return s.e('RegionLoad','i64x1',a=slot,b=idx)
    def rs(s,slot,idx,v): return s.e('RegionStore','i64x1',a=slot,b=idx,c=v)
    def cd(s,seg,off): return s.e('ConstDataLoad','i64x1',proof=CDPROOF.get(seg,0),a=seg,b=off)
    def open(s,kind,label,proof=None):
        if kind=='Block': s.e('Block','i64x1',a=0,b=0)
        elif kind=='Loop': s.e('Loop','i64x1',proof=proof,a=0,b=0)
        s.scopes.append(label)
    def openif(s,mask,label):
        s.e('If','i64x1',a=mask,b=0); s.scopes.append(label)
    def els(s):
        s.e('Else','i64x1',a=0,b=0)
    def close(s):
        s.e('End','i64x1',a=0,b=0); s.scopes.pop()
    def depth(s,label):
        return len(s.scopes)-1-s.scopes.index(label)
    def br(s,label): return s.e('Br','i64x1',a=s.depth(label),b=0)
    def brif(s,mask,label): return s.e('BrIf','i64x1',a=mask,b=s.depth(label))
    def ret(s,v): return s.e('Return','i64x1',a=v,b=0)
    # f64
    def F(s,op,a,b): return s.e(op,'f64x1',a=a,b=b)
    def fcast(s,a): return s.e('Cast','f64x1',a=a,b=0)
    def icast(s,a): return s.e('Cast','i64x1',a=a,b=0)
    def fma(s,a,b,c): return s.e('Fma','f64x1',a=a,b=b,c=c)
    def fconst(s,v):
        k=('f',v)
        if k not in s.consts: s.consts[k]='$%skf%d'%(s.pfx,len(s.consts))
        return s.consts[k]
    def text(s):
        out=[]
        for v,n in s.consts.items():
            if isinstance(v,tuple): out.append('node %s = ConstF64 f64x1 const=%r'%(n,v[1]))
            else: out.append('node %s = ConstI64 i64x1 const_i64=%d'%(n,v))
        return out+s.body

# ---------------- tables ----------------
def tables():
    ids={}
    for k in range(8):
        ids[k]=((((1<<(8*k+7))*MAGIC)&M64)>>58)
    ids[8]=0
    T_mul=[0]*64; T_p10=[0]*64; T_kb=[0]*64
    for k in range(9):
        i=ids[k]
        T_mul[i]=(1<<(64-8*k))&M64 if k<8 else 1
        if k==0: T_mul[i]=0
        T_p10[i]=10**k
        T_kb[i]=8*k
    T_hm=[((1<<(64-8*b))&M64) if b>0 else 0 for b in range(8)]
    A=[];B=[];E=[]
    for Dp in range(16):
        D=min(Dp-8,6)
        E0=math.floor(D*math.log2(10))
        # exact floor of D*log2(10) using integer comparison safety
        M=57-E0
        a=M//2; b=M-a
        A.append(1<<a);B.append(1<<b);E.append(1075-M-1)
    T_bl=[(4+(t.bit_length())) for t in range(32)]
    T_pw=[10**k if k<19 else 0 for k in range(32)]
    return T_mul,T_p10,T_kb,T_hm,A,B,E,T_bl,T_pw

def hexseg(vals):
    return ''.join(struct.pack('<q',s64(v)).hex() for v in vals)

SEGS=tables()

SEG_MUL,SEG_P10,SEG_KB,SEG_HM,SEG_A,SEG_B,SEG_E,SEG_BL=3,4,5,6,7,8,9,10
SEG_POW10=11
CDHI={3:512,4:512,5:512,6:64,7:128,8:128,9:128,10:256,11:256}
for _i,(_seg,_hi) in enumerate(sorted(CDHI.items())): CDPROOF[_seg]=55+_i
def cd_proofs():
    return ''.join('proof %d rule=const_data_in_bounds target=%d lo=0 hi=%d witness=0\n'%(CDPROOF[sg],sg,CDHI[sg]) for sg in sorted(CDHI))

import os
STUB=os.environ.get('STUB','')
def gen_numrun(fid=12, lim=48):
    g=G('nr')
    TAG=504403158265495552
    KF64=562949953421312
    pd0=g.lg(0); targ=g.lg(1)
    t0=g.and_(targ,(1<<56)-1)
    neg0=g.and_(g.shr(targ,62),1)
    arr0=g.and_(g.shr(targ,61),1)
    g.ls(2,pd0); g.ls(3,neg0); g.ls(4,t0); g.ls(5,0); g.ls(6,arr0); g.ls(11,0)
    g.open('Block','OUT')
    g.open('Loop','LOOP',proof=50)
    g.open('Block','BAIL')

    def ldw(P):
        wi=g.shr(P,3); w0=g.rl(0,wi); wi1=g.add(wi,1); w1=g.rl(0,wi1)
        sh=g.and_(g.shl(P,3),56); lo=g.I('ShrU',w0,sh)
        mc=g.cd(SEG_HM,sh); hi=g.mul(w1,mc)
        return g.or_(lo,hi)
    def ldw2(P):
        wi=g.shr(P,3); w0=g.rl(0,wi); wi1=g.add(wi,1); w1=g.rl(0,wi1); wi2=g.add(wi,2); w2=g.rl(0,wi2)
        sh=g.and_(g.shl(P,3),56)
        mc=g.cd(SEG_HM,sh)
        W0=g.or_(g.I('ShrU',w0,sh),g.mul(w1,mc))
        W1=g.or_(g.I('ShrU',w1,sh),g.mul(w2,mc))
        return W0,W1
    def mk(W):
        x=g.xor(W,0x3030303030303030)
        t=g.add(x,0x7676767676767676)
        u=g.or_(t,x)
        nd=g.and_(u,0x8080808080808080)
        ng=g.sub(0,nd)
        low=g.and_(nd,ng)
        h=g.mul(low,MAGIC)
        ix8=g.and_(g.shr(h,55),0x1f8)
        return x,ix8
    def conv(y):
        a=g.mul(y,2561); b=g.shr(a,8); c=g.and_(b,0x00ff00ff00ff00ff)
        d=g.mul(c,6553601); e=g.shr(d,16); f=g.and_(e,0x0000ffff0000ffff)
        h=g.mul(f,42949672960001); return g.shr(h,32)

    def tail(hdrv,payload,q_):
        # lookahead window at q_
        Wq=ldw(q_)
        cc0=g.and_(Wq,255); cc1r=g.and_(g.shr(Wq,8),255); cc2=g.and_(g.shr(Wq,16),255)
        spi=g.tint(g.eq(cc1r,32))
        cc1=g.add(cc1r,g.mul(spi,g.sub(cc2,cc1r)))
        g.brif(g.eq(g.or_(cc0,32),101),'BAIL')
        t_=g.lg(4)
        t2=g.shl(t_,1); t21=g.add(t2,1)
        g.rs(2,t2,hdrv); g.rs(2,t21,payload)
        g.ls(4,g.add(t_,1))
        n1=g.add(g.lg(5),1)
        g.ls(5,n1)
        g.ls(11,q_)
        isc=g.eq(cc0,44)
        isd=g.ltu(g.sub(cc1,48),10)
        ism=g.eq(cc1,45)
        cond=g.mand(g.mand(isc,g.mor(isd,ism)),g.eq(g.lg(6),1))
        cond=g.mand(cond,g.lt(n1,lim))
        g.openif(cond,'IFC')
        mi=g.tint(ism)
        g.ls(3,mi)
        g.ls(2,g.add(g.add(g.add(q_,1),spi),mi))
        g.br('LOOP')
        g.close()
        g.br('OUT')

    pd=g.lg(2); neg=g.lg(3)
    W0=ldw(pd)
    x0,ix0=mk(W0)
    kb0=g.cd(SEG_KB,ix0)
    okk=g.ltu(g.sub(kb0,8),56)
    g.brif(g.mnot(okk),'BAIL')
    y0=g.mul(x0,g.cd(SEG_MUL,ix0)); iv=conv(y0)
    c0=g.and_(x0,255)
    term0=g.and_(g.I('ShrU',W0,kb0),255)
    izero=g.eq(c0,0)
    g.brif(g.mand(izero,g.gt(kb0,8)),'BAIL')
    k0=g.shr(kb0,3)
    isdot=g.eq(term0,46)
    p0=g.sub(pd,neg)
    hdr=g.or_(g.C(TAG),p0)
    g.openif(isdot,'IFDOT')
    # ---- float path
    pf0=g.add(g.add(pd,k0),1)
    nwords=g.e('RegionLen','i64x1',a=0,b=0)
    g.brif(g.mnot(g.lt(g.add(g.shr(pf0,3),2),nwords)),'BAIL')
    Wa,Wb=ldw2(pf0)
    xf,ixf=mk(Wa)
    x1,ix1=mk(Wb)
    kbf=g.cd(SEG_KB,ixf)
    kb1=g.cd(SEG_KB,ix1)
    vf=conv(g.mul(xf,g.cd(SEG_MUL,ixf)))
    v1=conv(g.mul(x1,g.cd(SEG_MUL,ix1)))
    full0=g.eq(kbf,64)
    gi=g.tint(full0)
    g.brif(g.mand(full0,g.eq(kb1,64)),'BAIL')
    acc0=g.add(g.mul(iv,g.cd(SEG_P10,ixf)),vf)
    p10m=g.add(g.mul(g.sub(g.cd(SEG_P10,ix1),1),gi),1)
    w=g.add(g.mul(acc0,p10m),g.mul(v1,gi))
    f=g.add(g.shr(kbf,3),g.mul(g.shr(kb1,3),gi))
    g.brif(g.eq(f,0),'BAIL')
    g.brif(g.gt(g.add(k0,f),18),'BAIL')
    # zero count of first frac window
    nzt=g.add(xf,0x7f7f7f7f7f7f7f7f); nzu=g.or_(nzt,xf); nz=g.and_(nzu,0x8080808080808080)
    nzn=g.sub(0,nz); lowz=g.and_(nz,nzn)
    ixz=g.and_(g.shr(g.mul(lowz,MAGIC),55),0x1f8)
    kbz_=g.cd(SEG_KB,ixz)
    if STUB=='conv':
        bits=g.or_(w,g.shl(neg,63))
    else:
        # conversion
        pw=g.cd(SEG_POW10,g.and_(g.shl(f,3),0xf8)); pf64=g.fcast(pw)
        nw=g.sub(0,w)
        wh=g.fcast(w); nwh=g.fcast(nw)
        wi_=g.icast(wh); wl=g.sub(w,wi_); wlf=g.fcast(wl)
        ip=g.F('Div',g.fconst(1.0),pf64)
        q=g.F('Mul',wh,ip)
        rp=g.fma(q,pf64,nwh)
        s_=g.F('Sub',wlf,rp)
        d=g.F('Mul',s_,ip)
        dA=g.fconst(1.0+2.0**-44); dB=g.fconst(1.0-2.0**-44)
        v1_=g.fma(d,dA,q); v2_=g.fma(d,dB,q)
        okv=g.e('CmpEq','maskx1',a=v1_,b=v2_)
        g.brif(g.mnot(okv),'BAIL')
        z=g.shr(kbz_,3)
        Dz=g.xor(z,-1)
        Di=g.sub(k0,1)
        iz=g.tint(izero)
        D=g.add(Di,g.mul(iz,g.sub(Dz,Di)))
        g.brif(g.mand(izero,g.eq(kbz_,64)),'BAIL')
        Dp8=g.and_(g.shl(g.add(D,8),3),0x78)
        Af=g.fcast(g.cd(SEG_A,Dp8)); Bf=g.fcast(g.cd(SEG_B,Dp8))
        y1=g.F('Mul',v1_,Af); y2=g.F('Mul',y1,Bf)
        s2=g.icast(y2)
        sg=g.ltu(g.sub(s2,1<<57),(1<<62)-(1<<57))
        g.brif(g.mnot(sg),'BAIL')
        tt=g.shr(s2,57)
        sh2=g.cd(SEG_BL,g.and_(g.shl(tt,3),0xf8))
        mm=g.I('ShrU',s2,sh2)
        Eb=g.cd(SEG_E,Dp8)
        E=g.add(Eb,sh2)
        bits0=g.add(g.shl(E,52),mm)
        wz=g.eq(w,0)
        bits1=g.mul(bits0,g.sub(1,g.tint(wz)))
        bits=g.or_(bits1,g.shl(neg,63))
        bits=bits
    tail(g.or_(hdr,g.C(KF64)),bits,g.add(pf0,f))
    g.els()
    # ---- integer path
    g.brif(g.mand(g.eq(iv,0),g.eq(neg,1)),'BAIL')
    nm=g.sub(0,neg)
    tail(hdr,g.add(g.xor(iv,nm),neg),g.add(pd,k0))
    g.close()  # IFDOT
    g.br('OUT')
    g.close()  # BAIL
    g.br('OUT')
    g.close()  # LOOP
    g.close()  # OUT
    n=g.lg(5)
    isz=g.eq(n,0)
    g.openif(isz,'IFZ')
    g.ret(g.C(-1))
    g.close()
    res=g.or_(g.lg(11),g.shl(n,32))
    g.e('End','i64x1',a=res,b=1)
    assert not g.scopes
    lines=['# func 12: num_run(pd, t | neg<<62 | arr<<61) -> -1 | endpos | count<<32',
           'node $fn_nr = Func i64x1 a=%d b=0'%fid]
    lines+=g.text()
    return '\n'.join(lines)+'\n'

def gen_numrun2(fid=12, lim=48):
    """chain wrapper around the existing num_fast (func 11)"""
    g=G('nr')
    pd0=g.lg(0); targ=g.lg(1)
    t0=g.and_(targ,(1<<56)-1)
    neg0=g.and_(g.shr(targ,62),1)
    arr0=g.and_(g.shr(targ,61),1)
    g.ls(2,pd0); g.ls(3,neg0); g.ls(4,t0); g.ls(5,0); g.ls(6,arr0); g.ls(11,0)
    g.open('Block','OUT')
    g.open('Loop','LOOP',proof=50)
    g.open('Block','BAIL')
    def ldw(P):
        wi=g.shr(P,3); w0=g.rl(0,wi); wi1=g.add(wi,1); w1=g.rl(0,wi1)
        sh=g.and_(g.shl(P,3),56); lo=g.I('ShrU',w0,sh)
        mc=g.cd(SEG_HM,sh); hi=g.mul(w1,mc)
        return g.or_(lo,hi)
    pd=g.lg(2); neg=g.lg(3); t=g.lg(4)
    ta=g.or_(t,g.shl(neg,62))
    r=g.e('Call','i64x1',a=11,b=pd,c=ta)
    g.brif(g.lt(r,0),'BAIL')
    g.ls(4,g.add(t,1))
    n1=g.add(g.lg(5),1); g.ls(5,n1)
    g.ls(11,r)
    Wq=ldw(r)
    cc0=g.and_(Wq,255); cc1r=g.and_(g.shr(Wq,8),255); cc2=g.and_(g.shr(Wq,16),255)
    spi=g.tint(g.eq(cc1r,32))
    cc1=g.add(cc1r,g.mul(spi,g.sub(cc2,cc1r)))
    isc=g.eq(cc0,44)
    isd=g.ltu(g.sub(cc1,48),10)
    ism=g.eq(cc1,45)
    cond=g.mand(g.mand(isc,g.mor(isd,ism)),g.eq(g.lg(6),1))
    cond=g.mand(cond,g.lt(n1,lim))
    g.openif(cond,'IFC')
    mi=g.tint(ism)
    g.ls(3,mi)
    g.ls(2,g.add(g.add(g.add(r,1),spi),mi))
    g.br('LOOP')
    g.close()
    g.br('OUT')
    g.close()  # BAIL
    g.br('OUT')
    g.close()  # LOOP
    g.close()  # OUT
    n=g.lg(5)
    isz=g.eq(n,0)
    g.openif(isz,'IFZ')
    g.ret(g.C(-1))
    g.close()
    res=g.or_(g.lg(11),g.shl(n,32))
    g.e('End','i64x1',a=res,b=1)
    assert not g.scopes
    lines=['# func 12: num_run2',
           'node $fn_nr = Func i64x1 a=%d b=0'%fid]
    lines+=g.text()
    return '\n'.join(lines)+'\n'

def data_text():
    T_mul,T_p10,T_kb,T_hm,A,B,E,T_bl,T_pw=SEGS
    out=[]
    for i,v in enumerate([T_mul,T_p10,T_kb,T_hm,A,B,E,T_bl,T_pw]):
        out.append('data seg %d hex "%s"'%(3+i,hexseg(v)))
    return '\n'.join(out)+'\n'

if __name__=='__main__':
    open('nf_run.txt','w').write('# ---------------------------------------------------------------------------------------------\n'+gen_numrun())
    open('nf_data.txt','w').write(data_text())
