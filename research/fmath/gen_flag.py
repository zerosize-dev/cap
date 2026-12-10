#!/usr/bin/env python3
# Exact IEEE-754 "bit-field machine" kernels.  slot0 = input words viewed as f64, slot1 = f64 out.
from kgen import *
T=lambda c: c<<56
def Dgt(k, v, bound_bits): return k.gt(v, k.c(b2d(bound_bits-1)))   # v >= bound   (bound_bits >= 1, finite)
def Dlt(k, v, bound_bits): return k.lt(v, k.c(b2d(bound_bits)))     # v <  bound
PHI = (2.0**52+1.0)*2.0**-100
ONEMU = 1.0-2.0**-53

def normalize(k, v):
    """exact mantissa integer m (52 bits, = bits[51:0] of v) for a normal positive v (any exponent in [2^-511,2^1023]).
       q = fl(v*phi'), r = fl(q*(1-u)), U' = q - r = ufp(v)*2^-100 (Rump), t' = v/U' = 2^100 * (1.m), m = t'*2^-48 - 2^52 (exact fma)."""
    q = k.mul(v, k.c(PHI)); r = k.mul(q, k.c(ONEMU)); U = k.sub(q, r)
    t = k.div(v, U)
    return k.fma(t, k.c(2.0**-48), k.c(-(2.0**52)))

def bytes_of_m(k, m, nb=6):
    f=[m]
    for j in range(1,nb+1):
        f.append(k.floor(k.mul(m, k.c(2.0**(-8*j)))))
    b=[k.fma(f[j+1], k.c(-256.0), f[j]) for j in range(nb)]
    return b, f

def quiet7(k, v):
    m1=k.mand(Dgt(k,v,T(0x20)), Dlt(k,v,T(0x22)))
    m2=k.mand(Dgt(k,v,T(0x23)), Dlt(k,v,T(0x5C)))
    m3=k.mand(Dgt(k,v,T(0x5D)), k.lt(v, k.c(float("inf"))))
    return k.mor(k.mor(m1,m2),m3)

def flagA(fid, nb=6, out="flag"):
    """attention flag (1.0) for bytes 0..5 and 7 of the word: '"', '\\', <0x20, >=0x80; 0.0 = all of those bytes quiet"""
    k=K(fid); v=k.load(0)
    q7=quiet7(k,v)
    m=normalize(k,v)
    b,f=bytes_of_m(k,m,nb)
    P=None; mn=None; mx=None
    for x in b:
        Q=k.fma(x, k.sub(x,k.c(126.0)), k.c(3128.0))
        P=Q if P is None else k.mul(P,Q)
        mn=x if mn is None else k.mn(mn,x)
        mx=x if mx is None else k.mx(mx,x)
    qm=k.mand(k.gt(k.mul(P,P),k.c(0.0)), k.mand(k.gt(mn,k.c(31.5)), k.lt(mx,k.c(127.5))))
    quiet=k.mand(q7,qm)
    # output 1.0 where NOT quiet: out = 1 - quiet?  use sel(quiet,1.0) -> 1.0 quiet / 0.0 attention (consumer tests == 0)
    k.store(1, k.sel(quiet,k.c(1.0))); k.finish(); return k

def flag7only(fid):
    k=K(fid); v=k.load(0); k.store(1,k.sel(quiet7(k,v),k.c(1.0))); k.finish(); return k

def dbg(fid, what):
    k=K(fid); v=k.load(0); m=normalize(k,v)
    if what=="m": k.store(1,m)
    elif what=="u":
        q=k.mul(v,k.c(PHI)); r=k.mul(q,k.c(ONEMU)); k.store(1,k.sub(q,r))
    elif what.startswith("b"):
        j=int(what[1:]); b,f=bytes_of_m(k,m,6); k.store(1,b[j])
    elif what=="n6":
        b,f=bytes_of_m(k,m,6); k.store(1,f[6])
    k.finish(); return k

def copyk(fid):
    k=K(fid); k.store(1,k.load(0)); k.finish(); return k
def norm_only(fid):  # cost of normalization alone
    k=K(fid); v=k.load(0); k.store(1,normalize(k,v)); k.finish(); return k


KSUB = float(0x202020202020)
DMIN = b2d(T(0x20))
def normalize2(k, v):
    """clamped (no denormals), exact m' = m - 0x202020202020 (can be negative) """
    v = k.mx(v, k.c(DMIN))
    q = k.mul(v, k.c(PHI)); r = k.mul(q, k.c(ONEMU)); U = k.sub(q, r)
    t = k.div(v, U)
    return k.fma(t, k.c(2.0**-48), k.c(-(2.0**52)-KSUB))

def quiet7b(k, v):
    a = k.gt(v, k.c(b2d(T(0x20)-1)))
    r = []
    for cc in (0x22, 0x5C):
        lo, hi = b2d(T(cc)), b2d(T(cc+1))
        mid, hw = (lo+hi)/2, (hi-lo)/2          # exact: hi = 2^16 lo
        r.append(k.gt(k.abs_(k.sub(v, k.c(mid))), k.c(hw)))
    return k.mand(a,k.mand(r[0],r[1]))

def flagA2(fid):
    k=K(fid); v=k.load(0)
    q7=quiet7(k,v)
    m=normalize2(k,v)
    f=[m]; 
    for j in range(1,7): f.append(k.floor(k.mul(m,k.c(2.0**(-8*j)))))
    P=None; mx=None
    for j in range(6):
        d=k.fma(f[j+1],k.c(-256.0),f[j])
        Q=k.fma(d,k.sub(d,k.c(62.0)),k.c(120.0))
        P=Q if P is None else k.mul(P,Q)
        mx=d if mx is None else k.mx(mx,d)
    qm=k.mand(k.gt(k.mul(P,P),k.c(0.0)), k.lt(mx,k.c(95.5)))
    k.store(1,k.sel(k.mand(q7,qm),k.c(1.0))); k.finish(); return k

def flagA3(fid):  # as A2 but abs-distance byte7 test
    k=K(fid); v=k.load(0)
    q7=quiet7b(k,v)
    m=normalize2(k,v)
    f=[m]
    for j in range(1,7): f.append(k.floor(k.mul(m,k.c(2.0**(-8*j)))))
    P=None; mx=None
    for j in range(6):
        d=k.fma(f[j+1],k.c(-256.0),f[j])
        Q=k.fma(d,k.sub(d,k.c(62.0)),k.c(120.0))
        P=Q if P is None else k.mul(P,Q)
        mx=d if mx is None else k.mx(mx,d)
    qm=k.mand(k.gt(k.mul(P,P),k.c(0.0)), k.lt(mx,k.c(95.5)))
    k.store(1,k.sel(k.mand(q7,qm),k.c(1.0))); k.finish(); return k

def flagB(fid):   # in place: slot1[k] &= quiet7(window k at +7 bytes)   (slot1 = FA + 8 bytes)
    k=K(fid); v=k.load(0); old=k.load(1)
    k.store(1,k.sel(quiet7b(k,v),old)); k.finish(); return k

def dbgd(fid,j):
    k=K(fid); v=k.load(0); m=normalize2(k,v); f=[m]
    for i in range(1,7): f.append(k.floor(k.mul(m,k.c(2.0**(-8*i)))))
    k.store(1,k.fma(f[j+1],k.c(-256.0),f[j])); k.finish(); return k

def normalize3(k, v):
    """like normalize2 but also returns U' = ufp(v)*2^-100"""
    v = k.mx(v, k.c(DMIN))
    q = k.mul(v, k.c(PHI)); r = k.mul(q, k.c(ONEMU)); U = k.sub(q, r)
    t = k.div(v, U)
    return k.fma(t, k.c(2.0**-48), k.c(-(2.0**52)-KSUB)), U

def hh_of(k, U):
    """exponent-nibble of byte 6 as 2^h (h = e mod 16, e = biased exponent in [512,2047]):
       binary long division of e-512 by 16 done in the exponent domain (conditional multiply by 2^-S).
       (2^-S - 1) is not exact for S>53, so the select uses a mask and its complement: y' = y*(m?2^-S:1)."""
    y = U
    for S in (1024,512,256,128,64,32,16):
        thr = 2.0**(S-612)
        m1 = k.gt(y, k.c(thr))                 # e >= 512+S
        m2 = k.lt(y, k.c(2*thr))               # complement (y is a power of two)
        if S==1024:   # 2^-1024 is a denormal constant (assists): apply 2^-512 twice
            f = k.add(k.sel(m1, k.c(2.0**-512)), k.sel(m2, k.c(1.0)))
            y = k.mul(k.mul(y, f), f)
        else:
            f = k.add(k.sel(m1, k.c(2.0**-S)), k.sel(m2, k.c(1.0)))
            y = k.mul(y, f)
    return k.mul(y, k.c(2.0**611))              # 2^h, h in 0..15

def flagFull(fid, nsteps=None):
    k=K(fid); v=k.load(0)
    q7=quiet7b(k,v)
    m,U=normalize3(k,v)
    f=[m]
    for j in range(1,7): f.append(k.floor(k.mul(m,k.c(2.0**(-8*j)))))
    P=None; mx=None
    for j in range(6):
        d=k.fma(f[j+1],k.c(-256.0),f[j])
        Q=k.fma(d,k.sub(d,k.c(62.0)),k.c(120.0))
        P=Q if P is None else k.mul(P,Q)
        mx=d if mx is None else k.mx(mx,d)
    hh=hh_of(k,U)
    cv=k.fma(hh,k.c(16.0),f[6])                         # 16*2^h + n6 ; quote -> 66, backslash -> 524
    Q6=k.fma(cv,k.sub(cv,k.c(590.0)),k.c(66.0*524.0))
    P=k.mul(P,Q6)
    q6=k.mand(k.gt(hh,k.c(3.0)),k.lt(hh,k.c(129.0)))
    qm=k.mand(k.mand(k.gt(k.mul(P,P),k.c(0.0)), k.lt(mx,k.c(95.5))), k.mand(q6,q7))
    k.store(1,k.sel(qm,k.c(1.0))); k.finish(); return k

if __name__=="__main__":
    ks=[("copy",copyk(0)),("flagA",flagA(1)),("flag7",flag7only(2)),("norm",norm_only(3)),
        ("dm",dbg(4,"m")),("du",dbg(5,"u")),("dn6",dbg(6,"n6"))]
    for j in range(6): ks.append((f"db{j}",dbg(7+j,f"b{j}")))
    ks+= [("flagA2",flagA2(13)),("flagA3",flagA3(14)),("flagB",flagB(15))]
    for j in range(6): ks.append((f"dd{j}",dbgd(16+j,j)))
    ks.append(("flagFull",flagFull(22)))
    def dh(fid):
        k=K(fid); v=k.load(0); m,U=normalize3(k,v); k.store(1,hh_of(k,U)); k.finish(); return k
    ks.append(("dhh",dh(23)))
    build(ks,"flag.rls")
