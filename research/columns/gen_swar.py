#!/usr/bin/env python3
# Scalar 64-bit SWAR baseline: per 64-byte block produce 64-bit masks (one i64 store each).
# Variants: q   = {quote}
#           qs  = {quote, structural {}[]:,}
#           qbsw= {quote, backslash, structural, whitespace(space \n \t \r)}
import sys
from rg import *
CL = {
 'Q': [0x22], 'B': [0x5C], 'S': [0x7B,0x7D,0x5B,0x5D,0x3A,0x2C], 'W': [0x20,0x0A,0x09,0x0D],
}
VARIANTS = {'q': 'Q', 'qs': 'QS', 'qbsw': 'QBSW'}

def gen_func(fid, groups):
    f = F(fid)
    nout = len(groups)
    f.lset(1, f.c(0)); f.lset(0, f.c(0)); f.lset(2, f.c(0))  # budget placeholders (local 0 = nblk arg)
    # args: local0 = nblk.  use local1 = blk, local2 = budget, local3 = checksum
    f.lines.clear()
    f.lset(1, f.c(0)); f.lset(3, f.c(0))
    nb = f.lget(0)
    f.block(); f.loop(90)
    f.lset(2, f.c(0))
    f.block(); f.loop(91)
    bud = f.lget(2)
    f.brif(f.mnot(f.cmplt(bud, f.c(999999))), 1)
    f.lset(2, f.add(bud, f.c(1)))
    blk = f.lget(1)
    f.if_(f.mnot(f.cmplt(blk, f.lget(0))))
    f.ret(f.lget(3))
    f.end()
    base = f.shl(blk, f.c(3))
    acc = [None] * nout
    for j in range(8):
        w = f.rload(0, f.add(base, f.c(j)))
        for gi, g in enumerate(groups):
            hi = None
            for ch in g:
                e = eqhi(f, w, rep(ch))
                hi = e if hi is None else f.bor(hi, e)
            m = movemask8(f, hi)
            if j: m = f.shl(m, f.c(8 * j))
            acc[gi] = m if acc[gi] is None else f.bor(acc[gi], m)
    chk = f.lget(3)
    ob = f.mul(blk, f.c(nout))
    for gi in range(nout):
        f.rstore(1, f.add(ob, f.c(gi)), acc[gi])
        chk = f.bxor(chk, acc[gi])
    f.lset(3, chk)
    f.lset(1, f.add(blk, f.c(1)))
    f.br(0)
    f.end(); f.end()           # loop il, block ib
    f.br(0)
    f.end(); f.end()           # loop ol, block ob
    f.end(f.c(-1), 1)
    return f

def module(variants):
    funcs = [gen_func(i, [sum((CL[ch] for ch in g), []) if False else None for g in []]) for i in []]
    out = ["cap NONE", "export region sw.src 0", "export region sw.out 1"]
    fs = []
    for i, (name, gs) in enumerate(variants):
        groups = []
        for ch in gs:
            groups.append(CL[ch] if isinstance(ch, str) else ch)
        # for qs: groups = [Q], [S]; qbsw: [Q],[B],[S],[W]
        fs.append((name, gen_func(i, groups)))
    for i, (name, _) in enumerate(fs):
        out.append(f"export func sw::{name} {i}")
    for i, (name, _) in enumerate(fs):
        out.append(f'c_export {i} func={i} sym="sw_{name}" params=buf_ro(0),buf_mut(1),i64 ret=i64')
    out += ["proof 1 rule=region_decl target=0 lo=0 hi=33554432 witness=i64:plain",
            "proof 2 rule=region_decl target=1 lo=0 hi=33554432 witness=i64:plain"]
    k = 3
    for i in range(len(fs)):
        out.append(f"proof {k} rule=func_sig target={i} lo=1 hi=i64 witness=i64"); k += 1
    for i in range(len(fs)):
        out.append(f"proof {k} rule=func_region_effect func={i} slot=0 pre=leased post=leased"); k += 1
        out.append(f"proof {k} rule=func_region_effect func={i} slot=1 pre=owned post=owned"); k += 1
    out.append(LOOP_HDR.replace("90", str(k)).replace("91", str(k+1)))
    return "\n".join(out), fs, k

if __name__ == "__main__":
    # loop proof ids must be known before emitting bodies: fixed by construction (nf funcs)
    variants = [("q", "Q"), ("qs", "QS"), ("qbsw", "QBSW"), ("u7", [[0x22,0x7B,0x7D,0x5B,0x5D,0x3A,0x2C]]), ("u10", [[0x22,0x7B,0x7D,0x5B,0x5D,0x3A,0x2C,0x5C,0x20,0x0A]])]
    nf = len(variants)
    lp_outer = 3 + nf + 2 * nf  # next free proof id
    import rg
    txt_hdr, fs, k = module(variants)
    # patch loop proof ids used in bodies (90/91 -> k/k+1)
    body = "\n".join(f.text() for _, f in fs).replace("proof=90", f"proof={k}").replace("proof=91", f"proof={k+1}")
    open("swar.rls", "w").write(txt_hdr + "\n" + body + f"\noutput $fn_{nf-1}\n")
