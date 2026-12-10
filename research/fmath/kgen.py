#!/usr/bin/env python3
# Tiny generator for columnar-kernel .rls modules (slot0 = f64 input (buf_ro), slot1 = f64 output (buf_mut), arg0 = #lanes).
import struct
def d2b(d): return struct.unpack("<Q", struct.pack("<d", d))[0]
def b2d(b): return struct.unpack("<d", struct.pack("<Q", b))[0]
class K:
    def __init__(s, fid, extra_in=0):
        s.fid=fid; s.n=0; s.L=[]; s.consts={}
        s.L.append(f"node $fn_{fid} = Func f64x1 fg=0 pol=l1 proof=0 tok=pure a={fid} b=0")
        s.L.append(f"node $f{fid}_n = LocalGet i64x1 fg=0 pol=l1 proof=0 tok=pure a=0 b=0")
        s.nn=f"$f{fid}_n"
    def nm(s): s.n+=1; return f"$f{s.fid}_v{s.n}"
    def op(s, opc, lane, **kw):
        nm=s.nm(); a=" ".join(f"{k}={v}" for k,v in kw.items())
        s.L.append(f"node {nm} = {opc} {lane} fg=1 pol=simd proof=0 tok=pure {a}")
        return nm
    def c(s, v, lane="f64x4"):
        k=(repr(float(v)),lane)
        if k not in s.consts:
            nm=s.nm(); s.L.append(f"node {nm} = ConstF64 {lane} const={repr(float(v))}"); s.consts[k]=nm
        return s.consts[k]
    def load(s, slot): return s.op("RegionColumn","f64x4",a=slot,b=s.nn)
    def store(s, slot, x): return s.op("RegionColumnStore","f64x4",a=slot,b=s.nn,c=x)
    def add(s,a,b): return s.op("Add","f64x4",a=a,b=b)
    def sub(s,a,b): return s.op("Sub","f64x4",a=a,b=b)
    def mul(s,a,b): return s.op("Mul","f64x4",a=a,b=b)
    def div(s,a,b): return s.op("Div","f64x4",a=a,b=b)
    def fma(s,a,b,c_): return s.op("Fma","f64x4",a=a,b=b,c=c_)
    def floor(s,a): return s.op("Floor","f64x4",a=a,b=0)
    def mn(s,a,b): return s.op("Min","f64x4",a=a,b=b)
    def mx(s,a,b): return s.op("Max","f64x4",a=a,b=b)
    def abs_(s,a): return s.op("Abs","f64x4",a=a,b=0)
    def lt(s,a,b): return s.op("CmpLt","maskx4",a=a,b=b)
    def gt(s,a,b): return s.op("CmpGt","maskx4",a=a,b=b)
    def eq(s,a,b): return s.op("CmpEq","maskx4",a=a,b=b)
    def mand(s,a,b): return s.op("MaskAnd","maskx4",a=a,b=b)
    def mor(s,a,b): return s.op("MaskOr","maskx4",a=a,b=b)
    def sel(s,m,x): return s.op("SelectZero","f64x4",a=m,b=x)
    def finish(s, res=None):
        if res is None: res=s.c(0.0,"f64x1")
        s.L.append(f"node $f{s.fid}_ret = Return f64x1 fg=0 pol=l1 proof=0 tok=pure a={res} b=0")
        s.L.append(f"node $f{s.fid}_end = End i64x1 fg=0 pol=l1 proof=0 tok=pure a=0 b=0")
    def reduce_sum(s,x): return s.op("ReduceSum","f64x1",a=x,b=0)

def build(kernels, path, nslots=2):
    """kernels: list of (name, K). slot0 ro f64, slots 1.. mut f64 (slot 1 out, optionally slot 2 second out/in)."""
    ex="\n".join(f"export func k::{n} {i}" for i,(n,_) in enumerate(kernels))
    regs="\n".join(f"export region k.r{j} {j}" for j in range(nslots))
    params=",".join(["buf_ro(0)"]+[f"buf_mut({j})" for j in range(1,nslots)]+["i64"])
    cx="\n".join(f'c_export {i} func={i} sym="k_{n}" params={params} ret=f64' for i,(n,_) in enumerate(kernels))
    out=["cap NONE",regs,ex,cx]
    p=1
    for j in range(nslots):
        out.append(f"proof {p} rule=region_decl target={j} lo=0 hi=33554432 witness=f64:plain"); p+=1
    for i in range(len(kernels)):
        out.append(f"proof {p} rule=func_sig target={i} lo=1 hi=i64 witness=f64"); p+=1
        out.append(f"proof {p} rule=func_region_effect func={i} slot=0 pre=leased post=leased"); p+=1
        for j in range(1,nslots):
            out.append(f"proof {p} rule=func_region_effect func={i} slot={j} pre=owned post=owned"); p+=1
    for _,k in kernels: out+=k.L
    out.append(f"output $fn_{len(kernels)-1}")
    open(path,"w").write("\n".join(out)+"\n")
