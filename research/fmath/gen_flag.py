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

if __name__=="__main__":
    ks=[("copy",copyk(0)),("flagA",flagA(1)),("flag7",flag7only(2)),("norm",norm_only(3)),
        ("dm",dbg(4,"m")),("du",dbg(5,"u")),("dn6",dbg(6,"n6"))]
    for j in range(6): ks.append((f"db{j}",dbg(7+j,f"b{j}")))
    build(ks,"flag.rls")
