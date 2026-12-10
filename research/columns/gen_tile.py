#!/usr/bin/env python3
# Tiled 4-plane exact-integer column pipeline (best column design found):
#  feed : scalar, i64 word -> 4 planes of exact 16-bit values as f64 (plane k = bytes 2k,2k+1 of the word), TW words per tile
#  kern : columnar kernel; per plane: hi=Floor(v/256), lo=v-256*hi ; classify both halves (nc char compares, OR), 
#         weight by 2^byteidx (SelectZero + Add) => one f64 per word holding the 8-bit class mask (0..255)
#  pack : scalar, Cast f64->i64, shift, OR 8 words into a 64-bit block mask, RegionStore
#  main : loop over tiles
import sys
from rg import *
TW = 256
CLS = [34,123,125,91,93,58,44,92,32,10]
def simple_loop(f, lp, bodyfn, nvar):
    f.block(); f.loop(lp)
    bud = f.lget(7); f.brif(f.mnot(f.cmplt(bud, f.c(999999))), 1); f.lset(7, f.add(bud, f.c(1)))
    bodyfn()
    f.end(); f.end()
def feed(fid, lp):
    f = F(fid)           # local0 = t0 (first word of tile)
    f.lset(1, f.c(0)); f.lset(7, f.c(0))
    f.block(); f.loop(lp)
    bud = f.lget(7); f.brif(f.mnot(f.cmplt(bud, f.c(999999))), 1); f.lset(7, f.add(bud, f.c(1)))
    i = f.lget(1)
    f.if_(f.mnot(f.cmplt(i, f.c(TW)))); f.ret(f.c(0)); f.end()
    w = f.rload(0, f.add(f.lget(0), i))
    for k in range(4):
        v = w if k == 0 else f.shr(w, f.c(16*k))
        if k != 3: v = f.band(v, f.c(0xFFFF))
        d = f.op("Cast", "f64x1", a=v, b=0)
        f.rstore(1 + k, i, d, "f64x1")
    f.lset(1, f.add(i, f.c(1)))
    f.br(0); f.end(); f.end(); f.end(f.c(0), 1)
    return f
def kernel(fid, nc):
    P = f"k{fid}_"
    L = [f"node $fn_{fid} = Func f64x1 fg=0 pol=l1 proof=0 tok=pure a={fid} b=0",
         f"node ${P}n = LocalGet i64x1 fg=0 pol=l1 proof=0 tok=pure a=0 b=0"]
    def N(name, op, lane, **kw):
        a = " ".join(f"{k}={v}" for k, v in kw.items())
        L.append(f"node ${P}{name} = {op} {lane} fg=1 pol=simd proof=0 tok=pure {a}")
    def C(name, v, lane="f64x4"): L.append(f"node ${P}{name} = ConstF64 {lane} const={v}")
    C("inv", 1/256.0); C("m256", -256.0)
    for i in range(nc): C(f"c{i}", float(CLS[i]))
    total = None
    for k in range(4):
        N(f"x{k}", "RegionColumn", "f64x4", a=1+k, b=f"${P}n")
        N(f"h0{k}", "Mul", "f64x4", a=f"${P}x{k}", b=f"${P}inv")
        N(f"hi{k}", "Floor", "f64x4", a=f"${P}h0{k}", b=0)
        N(f"lo{k}", "Fma", "f64x4", a=f"${P}hi{k}", b=f"${P}m256", c=f"${P}x{k}")
        for h, src in ((0, f"lo{k}"), (1, f"hi{k}")):
            acc = None
            for i in range(nc):
                N(f"m{k}{h}_{i}", "CmpEq", "maskx4", a=f"${P}{src}", b=f"${P}c{i}")
                if acc is None: acc = f"${P}m{k}{h}_{i}"
                else:
                    N(f"o{k}{h}_{i}", "MaskOr", "maskx4", a=acc, b=f"${P}m{k}{h}_{i}"); acc = f"${P}o{k}{h}_{i}"
            C(f"w{k}{h}", float(1 << (2*k+h)))
            N(f"s{k}{h}", "SelectZero", "f64x4", a=acc, b=f"${P}w{k}{h}")
            if total is None: total = f"${P}s{k}{h}"
            else:
                N(f"t{k}{h}", "Add", "f64x4", a=total, b=f"${P}s{k}{h}"); total = f"${P}t{k}{h}"
    N("st", "RegionColumnStore", "f64x4", a=5, b=f"${P}n", c=total)
    L += [f"node ${P}res = ConstF64 f64x1 const=0.0", f"node ${P}ret = Return f64x1 a=${P}res b=0", f"node ${P}end = End i64x1 a=0 b=0"]
    return "\n".join(L)
def pack(fid, lp):
    f = F(fid)           # local0 = t0 word idx of tile (multiple of 8) ; local1 = block j ; local7 = budget; local2 = chk
    f.lset(1, f.c(0)); f.lset(7, f.c(0)); f.lset(2, f.c(0))
    f.block(); f.loop(lp)
    bud = f.lget(7); f.brif(f.mnot(f.cmplt(bud, f.c(999999))), 1); f.lset(7, f.add(bud, f.c(1)))
    j = f.lget(1)
    f.if_(f.mnot(f.cmplt(j, f.c(TW // 8)))); f.ret(f.lget(2)); f.end()
    base = f.shl(j, f.c(3))
    acc = None
    for q in range(8):
        d = f.rload(5, f.add(base, f.c(q)) if q else base, "f64x1")
        v = f.op("Cast", "i64x1", a=d, b=0)
        if q: v = f.shl(v, f.c(8*q))
        acc = v if acc is None else f.bor(acc, v)
    blk = f.add(f.shr(f.lget(0), f.c(3)), j)
    f.rstore(6, blk, acc)
    f.lset(2, f.bxor(f.lget(2), acc))
    f.lset(1, f.add(j, f.c(1)))
    f.br(0); f.end(); f.end(); f.end(f.c(0), 1)
    return f
def main(fid, kf):
    f = F(fid)      # local0 = nwords ; local1 = t0 ; local2 = chk
    f.lset(1, f.c(0)); f.lset(2, f.c(0)); f.lset(7, f.c(0))
    for s_ in range(1, 6): f.op("RegionNew", "f64x1", a=s_, b=f.c(TW))
    f.block(); f.loop(MAINLP)
    bud = f.lget(7); f.brif(f.mnot(f.cmplt(bud, f.c(999999))), 1); f.lset(7, f.add(bud, f.c(1)))
    t0 = f.lget(1)
    f.if_(f.mnot(f.cmplt(t0, f.lget(0)))); f.ret(f.lget(2)); f.end()
    f.op("Call", a=0, b=t0, c="none")
    f.op("Call", "f64x1", a=kf, b=f.c(TW), c="none")
    r = f.op("Call", a=2, b=t0, c="none")
    f.lset(2, f.bxor(f.lget(2), r))
    f.lset(1, f.add(t0, f.c(TW)))
    f.br(0); f.end(); f.end(); f.end(f.c(0), 1)
    return f
MAINLP = 999
def build(ncs=(1, 7, 10)):
    hdr = ["cap NONE", "export region t.src 0"] + [f"export region t.p{k} {1+k}" for k in range(4)] + ["export region t.m 5", "export region t.out 6"]
    ex = []; cx = []
    sg = ["proof 1 rule=region_decl target=0 lo=0 hi=33554432 witness=i64:plain"]
    for s in range(1, 6): sg.append(f"proof {s+1} rule=region_decl target={s} lo=0 hi=33554432 witness=f64:plain")
    sg.append("proof 7 rule=region_decl target=6 lo=0 hi=33554432 witness=i64:plain")
    pid = 8
    def proof(s):
        nonlocal pid; sg.append(f"proof {pid} " + s); pid += 1
    # func 0 feed, func 1 pack?? ids: callee id < caller id. feed=0, pack=2? keep: 0 feed, 1.. kernels, then pack, then mains.
    nk = len(ncs)
    pack_id = 1 + nk
    bodies = []
    proof("rule=func_sig target=0 lo=1 hi=i64 witness=i64")
    proof("rule=func_region_effect func=0 slot=0 pre=leased post=leased")
    for k in range(4): proof(f"rule=func_region_effect func=0 slot={1+k} pre=owned post=owned")
    bodies.append(feed(0, 700).text())
    for i, nc in enumerate(ncs):
        kf = 1 + i
        proof(f"rule=func_sig target={kf} lo=1 hi=i64 witness=f64")
        for s in range(1, 6): proof(f"rule=func_region_effect func={kf} slot={s} pre=owned post=owned")
        bodies.append(kernel(kf, nc))
    proof(f"rule=func_sig target={pack_id} lo=1 hi=i64 witness=i64")
    for s in (5, 6): proof(f"rule=func_region_effect func={pack_id} slot={s} pre=owned post=owned")
    bodies.append(pack(pack_id, 701).text())
    # patch pack call id in main (a=2 hard-coded) -> use pack_id
    for i, nc in enumerate(ncs):
        mid = pack_id + 1 + i; kf = 1 + i
        ex.append(f"export func t::tile{nc} {mid}")
        cx.append(f'c_export {i} func={mid} sym="t_tile{nc}" params=buf_ro(0),buf_mut(6),i64 ret=i64')
        proof(f"rule=func_sig target={mid} lo=1 hi=i64 witness=i64")
        for s in (0, 1, 2, 3, 4, 5, 6):
            e = 'leased' if s == 0 else 'owned'
            proof(f"rule=func_region_effect func={mid} slot={s} pre={e} post={e}")
        m = main(mid, kf).text().replace("Call i64x1  a=2 ", f"Call i64x1  a={pack_id} ").replace("a=2 b=", f"a={pack_id} b=") if False else main(mid, kf).text()
        bodies.append(m.replace(" Call i64x1 a=2 b=", f" Call i64x1 a={pack_id} b="))
    proof("rule=loop_bound target=0 lo=0 hi=1000000 witness=0"); lp = pid - 1
    txt = "\n".join(hdr + ex + cx + sg) + "\n" + "\n".join(bodies) + f"\noutput $fn_{pack_id+len(ncs)}\n"
    for p in ("proof=700", "proof=701", "proof=999"): txt = txt.replace(p, f"proof={lp}")
    open("tile.rls", "w").write(txt)
if __name__ == "__main__":
    build()
