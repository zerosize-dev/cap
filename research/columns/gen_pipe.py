#!/usr/bin/env python3
# P1: honest column pipeline over bytes:
#   widen (scalar loop: u8 -> f64 per byte, 8x memory) -> columnar kernel (compare classes, OR, SelectZero) -> f64 0/1 per byte out.
# Variants of kernel: nc classes (1 = quote only, 6 = structural, 10 = q+b+s+w).
import sys
from rg import *
UNROLL = 16
def widen(fid, lp):
    f = F(fid)
    f.lset(1, f.c(0))          # local1 = i (byte index) ; local0 = n
    f.block(); f.loop(lp)
    f.lset(2, f.c(0))
    f.block(); f.loop(lp+1)
    bud = f.lget(2)
    f.brif(f.mnot(f.cmplt(bud, f.c(999999))), 1)
    f.lset(2, f.add(bud, f.c(1)))
    i = f.lget(1)
    f.if_(f.mnot(f.cmplt(i, f.lget(0)))); f.ret(f.c(0)); f.end()
    for j in range(UNROLL):
        ix = f.add(i, f.c(j)) if j else i
        b = f.rload(0, ix, "u8x1")
        d = f.op("Cast", "f64x1", a=b, b=0)
        f.rstore(1, ix, d, "f64x1")
    f.lset(1, f.add(i, f.c(UNROLL)))
    f.br(0)
    f.end(); f.end(); f.br(0); f.end(); f.end()
    f.end(f.c(0), 1)
    return f
CLS = [34,92,123,125,91,93,58,44,32,10]
def kernel(fid, nc, k_in=1, k_out=2):
    L = [f"node $fn_{fid} = Func f64x1 fg=0 pol=l1 proof=0 tok=pure a={fid} b=0",
         f"node $k{fid}_n = LocalGet i64x1 fg=0 pol=l1 proof=0 tok=pure a=0 b=0"]
    P = f"k{fid}_"
    def N(name, op, lane, **kw):
        a = " ".join(f"{k}={v}" for k, v in kw.items())
        return f"node ${P}{name} = {op} {lane} fg=1 pol=simd proof=0 tok=pure {a}"
    L.append(N("x","RegionColumn","f64x4",a=k_in,b=f"${P}n"))
    L.append(f"node ${P}one = ConstF64 f64x4 const=1.0")
    acc = None
    for i in range(nc):
        L.append(f"node ${P}c{i} = ConstF64 f64x4 const={float(CLS[i])}")
        L.append(N(f"m{i}","CmpEq","maskx4",a=f"${P}x",b=f"${P}c{i}"))
        if acc is None: acc = f"${P}m{i}"
        else:
            L.append(N(f"o{i}","MaskOr","maskx4",a=acc,b=f"${P}m{i}")); acc = f"${P}o{i}"
    L.append(N("s","SelectZero","f64x4",a=acc,b=f"${P}one"))
    L.append(N("st","RegionColumnStore","f64x4",a=k_out,b=f"${P}n",c=f"${P}s"))
    L.append(f"node ${P}res = ConstF64 f64x1 const=0.0")
    L.append(f"node ${P}ret = Return f64x1 fg=0 pol=l1 proof=0 tok=pure a=${P}res b=0")
    L.append(f"node ${P}end = End i64x1 fg=0 pol=l1 proof=0 tok=pure a=0 b=0")
    return L
def build(path, ncs=(1,6,10)):
    # funcs: 0 widen; then for each nc: kernel func, pipe func
    funcs = []   # (name, params, lines)
    lp = None
    ids = {}
    nf = 1 + 2 * len(ncs)
    k = 3 + 0
    hdr = ["cap NONE","export region p.src 0","export region p.wide 1","export region p.out 2"]
    ex = ["export func p::widen 0"]; cx = ['c_export 0 func=0 sym="p_widen" params=buf_ro(0),buf_mut(1),i64 ret=i64']
    sg = ["proof 1 rule=region_decl target=0 lo=0 hi=33554432 witness=u8:plain",
          "proof 2 rule=region_decl target=1 lo=0 hi=33554432 witness=f64:plain",
          "proof 3 rule=region_decl target=2 lo=0 hi=33554432 witness=f64:plain"]
    pid = 4
    def proof(s):
        nonlocal pid; sg.append(f"proof {pid} "+s); pid += 1
    proof("rule=func_sig target=0 lo=1 hi=i64 witness=i64")
    proof("rule=func_region_effect func=0 slot=0 pre=leased post=leased")
    proof("rule=func_region_effect func=0 slot=1 pre=owned post=owned")
    bodies = []
    lp = 200  # placeholder, patched
    bodies.append(widen(0, lp).text())
    fid = 1
    for nc in ncs:
        kf, pf = fid, fid + 1
        ex += [f"export func p::kern{nc} {kf}", f"export func p::pipe{nc} {pf}"]
        cx += [f'c_export {kf} func={kf} sym="p_kern{nc}" params=buf_mut(1),buf_mut(2),i64 ret=f64',
               f'c_export {pf} func={pf} sym="p_pipe{nc}" params=buf_ro(0),buf_mut(1),buf_mut(2),i64 ret=f64']
        proof(f"rule=func_sig target={kf} lo=1 hi=i64 witness=f64")
        proof(f"rule=func_region_effect func={kf} slot=1 pre=owned post=owned")
        proof(f"rule=func_region_effect func={kf} slot=2 pre=owned post=owned")
        proof(f"rule=func_sig target={pf} lo=1 hi=i64 witness=f64")
        for s_ in (0,1,2):
            proof(f"rule=func_region_effect func={pf} slot={s_} pre={'leased' if s_==0 else 'owned'} post={'leased' if s_==0 else 'owned'}")
        bodies.append("\n".join(kernel(kf, nc)))
        # pipe: Call widen(n); Call kern(n); return
        P = f"p{pf}_"
        bodies.append("\n".join([
          f"node $fn_{pf} = Func f64x1 fg=0 pol=l1 proof=0 tok=pure a={pf} b=0",
          f"node ${P}n = LocalGet i64x1 a=0 b=0",
          f"node ${P}w = Call i64x1 a=0 b=${P}n c=none",
          f"node ${P}k = Call f64x1 a={kf} b=${P}n c=none",
          f"node ${P}e = End f64x1 a=${P}k b=1"]))
        fid += 2
    proof(f"rule=loop_bound target=0 lo=0 hi=64 witness=0"); lpo = pid-1
    proof(f"rule=loop_bound target=0 lo=0 hi=1000000 witness=0"); lpi = pid-1
    txt = "\n".join(hdr+ex+cx+sg)+"\n"+"\n".join(bodies)+f"\noutput $fn_{fid-1}\n"
    txt = txt.replace("proof=200", f"proof={lpo}").replace("proof=201", f"proof={lpi}")
    open(path,"w").write(txt)
if __name__=="__main__":
    build("pipe.rls")
