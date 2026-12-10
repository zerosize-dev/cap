#!/usr/bin/env python3
# Generates func 12 (num_run) for the Rul IR + data segments, and patches cap.rls.
import struct, math, sys, re

MAGIC = 2175216119781798973
M64 = (1<<64)-1
def s64(v):
    v &= M64
    return v-(1<<64) if v>>63 else v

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
    def cd(s,seg,off): return s.e('ConstDataLoad','i64x1',a=seg,b=off)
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
    for Dp in range(15):
        D=Dp-8
        E0=math.floor(D*math.log2(10))
        # exact floor of D*log2(10) using integer comparison safety
        M=57-E0
        a=M//2; b=M-a
        A.append(1<<a);B.append(1<<b);E.append(1075-M-1)
    T_bl=[(4+(t.bit_length())) for t in range(32)]
    return T_mul,T_p10,T_kb,T_hm,A,B,E,T_bl

def hexseg(vals):
    return ''.join(struct.pack('<q',s64(v)).hex() for v in vals)

SEGS=tables()
SEG_MUL,SEG_P10,SEG_KB,SEG_HM,SEG_A,SEG_B,SEG_E,SEG_BL=3,4,5,6,7,8,9,10
SEG_POW10=1

def gen_numrun(fid=12, lim=48):
    g=G('nr')
    TAG=504403158265495552
    KF64=562949953421312
    g.e('Func','i64x1',a=fid,b=0) if False else None
    # arg decode
    pd0=g.lg(0); targ=g.lg(1)
    kt=g.C(4611686018427387903) # not used for t mask beyond 2^61
    t0=g.and_(targ,(1<<56)-1)
    neg0=g.and_(g.shr(targ,62),1)
    arr0=g.and_(g.shr(targ,61),1)
    g.ls(2,pd0); g.ls(3,neg0); g.ls(4,t0); g.ls(5,0); g.ls(6,arr0); g.ls(11,0)
    g.open('Block','OUT')
    g.open('Loop','LOOP',proof=50)
    g.open('Block','BAIL')

    def ldw(P):
        wi=g.shr(P,3); w0=g.rl(0,wi); wi1=g.add(wi,1); w1=g.rl(0,wi1)
        b=g.and_(P,7); sh=g.shl(b,3); lo=g.I('ShrU',w0,sh)
        mc=g.cd(SEG_HM,sh); hi=g.mul(w1,mc)
        return g.or_(lo,hi)
    def win(P):
        W=ldw(P)
        x=g.xor(W,0x3030303030303030)
        t=g.add(x,0x7676767676767676)
        u=g.or_(t,x)
        nd=g.and_(u,0x8080808080808080)
        ng=g.sub(0,nd)
        low=g.and_(nd,ng)
        h=g.mul(low,MAGIC)
        ix=g.shr(h,58)
        ix8=g.shl(ix,3)
        return W,x,ix8
    def conv(y):
        a=g.mul(y,2561); b=g.shr(a,8); c=g.and_(b,0x00ff00ff00ff00ff)
        d=g.mul(c,6553601); e=g.shr(d,16); f=g.and_(e,0x0000ffff0000ffff)
        h=g.mul(f,42949672960001); return g.shr(h,32)

    pd=g.lg(2); neg=g.lg(3); t=g.lg(4)
    W0,x0,ix0=win(pd)
    kb0=g.cd(SEG_KB,ix0)
    okk=g.ltu(g.sub(kb0,8),56)
    g.brif(g.mnot(okk),'BAIL')
    y0=g.mul(x0,g.cd(SEG_MUL,ix0)); iv=conv(y0)
    c0=g.and_(x0,255)
    term0=g.and_(g.I('ShrU',W0,kb0),255)
    izero=g.eq(c0,0)
    lzb=g.mand(izero,g.gt(kb0,8))
    g.brif(lzb,'BAIL')
    k0=g.shr(kb0,3)
    isdot=g.eq(term0,46)
    p0=g.sub(pd,neg)
    hdr=g.or_(g.C(TAG),p0)
    g.openif(isdot,'IFDOT')
    # ---- float path
    pf0=g.add(g.add(pd,k0),1)
    Wf,xf,ixf=win(pf0)
    kbf=g.cd(SEG_KB,ixf)
    yf=g.mul(xf,g.cd(SEG_MUL,ixf))
    vf=conv(yf)
    acc=g.add(g.mul(iv,g.cd(SEG_P10,ixf)),vf)
    termf=g.and_(g.I('ShrU',Wf,kbf),255)
    g.ls(7,acc); g.ls(8,g.add(pf0,g.shr(kbf,3))); g.ls(9,termf)
    # zero count of first frac window
    nzt=g.add(xf,0x7f7f7f7f7f7f7f7f); nzu=g.or_(nzt,xf); nz=g.and_(nzu,0x8080808080808080)
    nzn=g.sub(0,nz); lowz=g.and_(nz,nzn)
    ixz=g.shl(g.shr(g.mul(lowz,MAGIC),58),3)
    kbz=g.cd(SEG_KB,ixz)
    g.ls(12,kbz)
    g.open('Block','B1')
    g.brif(g.ltu(kbf,64),'B1')
    g.open('Loop','L1',proof=50)
    pfl=g.lg(8)
    Wn,xn,ixn=win(pfl)
    kbn=g.cd(SEG_KB,ixn)
    yn=g.mul(xn,g.cd(SEG_MUL,ixn)); vn=conv(yn)
    accn=g.add(g.mul(g.lg(7),g.cd(SEG_P10,ixn)),vn)
    g.ls(7,accn)
    pfn=g.add(pfl,g.shr(kbn,3)); g.ls(8,pfn)
    g.ls(9,g.and_(g.I('ShrU',Wn,kbn),255))
    g.brif(g.ltu(kbn,64),'B1')
    g.brif(g.gt(g.sub(pfn,pf0),22),'BAIL')
    g.br('L1')
    g.close()  # L1
    g.close()  # B1
    pfe=g.lg(8); f=g.sub(pfe,pf0)
    g.brif(g.eq(f,0),'BAIL')
    nd_=g.add(k0,f)
    g.brif(g.gt(nd_,18),'BAIL')
    termF=g.lg(9)
    g.brif(g.eq(g.or_(termF,32),101),'BAIL')
    w=g.lg(7)
    # conversion
    pw=g.cd(SEG_POW10,g.shl(f,3)); pf64=g.fcast(pw)
    nw=g.sub(0,w)
    wh=g.fcast(w); nwh=g.fcast(nw)
    wi_=g.icast(wh); wl=g.sub(w,wi_); wlf=g.fcast(wl)
    q=g.F('Div',wh,pf64)
    rp=g.fma(q,pf64,nwh)
    s_=g.F('Sub',wlf,rp)
    d=g.F('Div',s_,pf64)
    dA=g.fconst(1.0+2.0**-44); dB=g.fconst(1.0-2.0**-44)
    v1=g.fma(d,dA,q); v2=g.fma(d,dB,q)
    okv=g.e('CmpEq','maskx1',a=v1,b=v2)
    g.brif(g.mnot(okv),'BAIL')
    # D
    kbz_=g.lg(12)
    z=g.shr(kbz_,3)
    Dz=g.xor(z,-1)
    Di=g.sub(k0,1)
    iz=g.tint(izero)
    D=g.add(Di,g.mul(iz,g.sub(Dz,Di)))
    g.brif(g.mand(izero,g.eq(kbz_,64)),'BAIL')
    Dp8=g.shl(g.add(D,8),3)
    Af=g.fcast(g.cd(SEG_A,Dp8)); Bf=g.fcast(g.cd(SEG_B,Dp8))
    y1=g.F('Mul',v1,Af); y2=g.F('Mul',y1,Bf)
    s2=g.icast(y2)
    sg=g.ltu(g.sub(s2,1<<57),(1<<62)-(1<<57))
    g.brif(g.mnot(sg),'BAIL')
    tt=g.shr(s2,57)
    sh2=g.cd(SEG_BL,g.shl(tt,3))
    mm=g.I('ShrU',s2,sh2)
    Eb=g.cd(SEG_E,Dp8)
    E=g.add(Eb,sh2)
    bits0=g.add(g.shl(E,52),mm)
    # w==0 -> bits 0
    wz=g.eq(w,0)
    bits1=g.mul(bits0,g.sub(1,g.tint(wz)))
    bits=g.or_(bits1,g.shl(neg,63))
    g.ls(13,g.or_(hdr,g.C(KF64))); g.ls(14,bits); g.ls(15,g.add(pfe,0))
    g.els()
    # ---- integer path
    g.brif(g.eq(g.or_(term0,32),101),'BAIL')
    g.brif(g.mand(g.eq(iv,0),g.eq(neg,1)),'BAIL')
    nm=g.sub(0,neg)
    g.ls(13,hdr); g.ls(14,g.add(g.xor(iv,nm),neg)); g.ls(15,g.add(pd,k0))
    g.close()  # IFDOT
    # ---- commit record
    t_=g.lg(4)
    t2=g.shl(t_,1); t21=g.add(t2,1)
    g.rs(2,t2,g.lg(13)); g.rs(2,t21,g.lg(14))
    g.ls(4,g.add(t_,1))
    g.ls(5,g.add(g.lg(5),1))
    q_=g.lg(15)
    g.ls(11,q_)
    # lookahead
    Wq=ldw(q_)
    cc0=g.and_(Wq,255); cc1=g.and_(g.shr(Wq,8),255)
    isc=g.eq(cc0,44)
    isd=g.ltu(g.sub(cc1,48),10)
    ism=g.eq(cc1,45)
    cond=g.mand(g.mand(isc,g.mor(isd,ism)),g.eq(g.lg(6),1))
    cond=g.mand(cond,g.lt(g.lg(5),lim))
    g.openif(cond,'IFC')
    mi=g.tint(ism)
    g.ls(3,mi)
    g.ls(2,g.add(g.add(q_,1),mi))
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
    lines=['# func 12: num_run(pd, t | neg<<62 | arr<<61) -> -1 | endpos | count<<32',
           'node $fn_nr = Func i64x1 a=%d b=0'%fid]
    lines+=g.text()
    return '\n'.join(lines)+'\n'

def data_text():
    T_mul,T_p10,T_kb,T_hm,A,B,E,T_bl=SEGS
    out=[]
    for i,v in enumerate([T_mul,T_p10,T_kb,T_hm,A,B,E,T_bl]):
        out.append('data seg %d hex "%s"'%(3+i,hexseg(v)))
    return '\n'.join(out)+'\n'

if __name__=='__main__':
    open('nf_run.txt','w').write('# ---------------------------------------------------------------------------------------------\n'+gen_numrun())
    open('nf_data.txt','w').write(data_text())
