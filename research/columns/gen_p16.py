#!/usr/bin/env python3
# P16: exact-integer 16-bit lanes.  feed: scalar i64 words -> 4 f64 lanes of (2 bytes each) ; kernel: split hi/lo with
# Floor/Fma then compare nc classes for each half, OR, store 0/1 f64 (lo-out, hi-out).  Lower bound: no bit packing.
from rg import *
def feed(fid, lp):
    f = F(fid)       # local0 = nwords
    f.lset(1, f.c(0))
    f.block(); f.loop(lp); f.lset(2, f.c(0)); f.block(); f.loop(lp+1)
    bud = f.lget(2); f.brif(f.mnot(f.cmplt(bud, f.c(999999))), 1); f.lset(2, f.add(bud, f.c(1)))
    i = f.lget(1)
    f.if_(f.mnot(f.cmplt(i, f.lget(0)))); f.ret(f.c(0)); f.end()
    w = f.rload(0, i)
    base = f.shl(i, f.c(2))
    for k in range(4):
        v = f.band(f.shr(w, f.c(16*k)) if k else w, f.c(0xFFFF))
        d = f.op("Cast", "f64x1", a=v, b=0)
        f.rstore(1, f.add(base, f.c(k)) if k else base, d, "f64x1")
    f.lset(1, f.add(i, f.c(1)))
    f.br(0); f.end(); f.end(); f.br(0); f.end(); f.end(); f.end(f.c(0), 1)
    return f
CLS = [34,92,123,125,91,93,58,44,32,10]
def kernel(fid, nc):
    P = f"k{fid}_"
    L = [f"node $fn_{fid} = Func f64x1 fg=0 pol=l1 proof=0 tok=pure a={fid} b=0",
         f"node ${P}n = LocalGet i64x1 fg=0 pol=l1 proof=0 tok=pure a=0 b=0"]
    def N(name, op, lane, **kw):
        a = " ".join(f"{k}={v}" for k, v in kw.items())
        L.append(f"node ${P}{name} = {op} {lane} fg=1 pol=simd proof=0 tok=pure {a}")
    def C(name, v, lane="f64x4"): L.append(f"node ${P}{name} = ConstF64 {lane} const={v}")
    N("x","RegionColumn","f64x4",a=1,b=f"${P}n")
    C("inv",1/256.0); C("m256",-256.0); C("one",1.0)
    N("h0","Mul","f64x4",a=f"${P}x",b=f"${P}inv")
    N("hi","Floor","f64x4",a=f"${P}h0",b=0)
    N("lo","Fma","f64x4",a=f"${P}hi",b=f"${P}m256",c=f"${P}x")
    for part, slot in (("lo",2),("hi",3)):
        acc=None
        for i in range(nc):
            C(f"c{part}{i}", float(CLS[i]))
            N(f"m{part}{i}","CmpEq","maskx4",a=f"${P}{part}",b=f"${P}c{part}{i}")
            if acc is None: acc=f"${P}m{part}{i}"
            else:
                N(f"o{part}{i}","MaskOr","maskx4",a=acc,b=f"${P}m{part}{i}"); acc=f"${P}o{part}{i}"
        N(f"s{part}","SelectZero","f64x4",a=acc,b=f"${P}one")
        N(f"st{part}","RegionColumnStore","f64x4",a=slot,b=f"${P}n",c=f"${P}s{part}")
    L += [f"node ${P}res = ConstF64 f64x1 const=0.0", f"node ${P}ret = Return f64x1 a=${P}res b=0", f"node ${P}end = End i64x1 a=0 b=0"]
    return "\n".join(L)
ncs=(1,6,10)
hdr=["cap NONE","export region s.src 0","export region s.f 1","export region s.lo 2","export region s.hi 3"]
ex=["export func s::feed 0"]; cx=['c_export 0 func=0 sym="s_feed" params=buf_ro(0),buf_mut(1),i64 ret=i64']
sg=["proof 1 rule=region_decl target=0 lo=0 hi=33554432 witness=i64:plain"]+[f"proof {k} rule=region_decl target={k-1} lo=0 hi=33554432 witness=f64:plain" for k in (2,3,4)]
pid=5
def proof(s):
    global pid; sg.append(f"proof {pid} "+s); pid+=1
proof("rule=func_sig target=0 lo=1 hi=i64 witness=i64")
proof("rule=func_region_effect func=0 slot=0 pre=leased post=leased")
proof("rule=func_region_effect func=0 slot=1 pre=owned post=owned")
bodies=[feed(0,300).text()]
fid=1
for nc in ncs:
    kf,pf=fid,fid+1
    ex+= [f"export func s::kern{nc} {kf}", f"export func s::pipe{nc} {pf}"]
    cx+= [f'c_export {kf} func={kf} sym="s_kern{nc}" params=buf_mut(1),buf_mut(2),buf_mut(3),i64 ret=f64',
          f'c_export {pf} func={pf} sym="s_pipe{nc}" params=buf_ro(0),buf_mut(1),buf_mut(2),buf_mut(3),i64 ret=f64']
    proof(f"rule=func_sig target={kf} lo=1 hi=i64 witness=f64")
    proof(f"rule=func_region_effect func={kf} slot=1 pre=owned post=owned")
    proof(f"rule=func_region_effect func={kf} slot=2 pre=owned post=owned")
    proof(f"rule=func_region_effect func={kf} slot=3 pre=owned post=owned")
    proof(f"rule=func_sig target={pf} lo=1 hi=i64 witness=f64")
    for s_ in range(4):
        e='leased' if s_==0 else 'owned'
        proof(f"rule=func_region_effect func={pf} slot={s_} pre={e} post={e}")
    bodies.append(kernel(kf,nc))
    P=f"p{pf}_"
    # pipe: n = nwords
    bodies.append("\n".join([f"node $fn_{pf} = Func f64x1 a={pf} b=0", f"node ${P}n = LocalGet i64x1 a=0 b=0",
       f"node ${P}w = Call i64x1 a=0 b=${P}n c=none",
       f"node ${P}c4 = ConstI64 i64x1 const_i64=2",
       f"node ${P}m = Shl i64x1 a=${P}n b=${P}c4",
       f"node ${P}k = Call f64x1 a={kf} b=${P}m c=none", f"node ${P}e = End f64x1 a=${P}k b=1"]))
    fid+=2
proof("rule=loop_bound target=0 lo=0 hi=64 witness=0"); lpo=pid-1
proof("rule=loop_bound target=0 lo=0 hi=1000000 witness=0"); lpi=pid-1
txt="\n".join(hdr+ex+cx+sg)+"\n"+"\n".join(bodies)+f"\noutput $fn_{fid-1}\n"
open("p16.rls","w").write(txt.replace("proof=300",f"proof={lpo}").replace("proof=301",f"proof={lpi}"))
