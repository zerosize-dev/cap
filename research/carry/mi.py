# multi-short-int decode kernels.  usage: python3 mi.py NAME mode   mode=word|byte|none
# returns S = sum over aligned words (no overlong digit run (>=5)) of the values of all runs ending in-word (partial leading run: in-word part);
# also adds count of overlong words << 40 .  C reference in mi_ref.c.
import sys; sys.path.insert(0, '.')
from rg import *
K = 0x0101010101010101; H = s64(0x8080808080808080); M7 = 0x7f7f7f7f7f7f7f7f; E16 = 0x00ff00ff00ff00ff
NAME, MODE = sys.argv[1], sys.argv[2]
f = Fn(0, 1)
len_ = f.get(0)
f.set(6, f.shr(f.add(len_, 7), 3)); f.set(1, 0); f.set(2, 0)
f.block(); f.loop("PROOF_LB")
i = f.get(1)
f.brif(f.mnot(f.lt(i, f.get(6))), 1)
w = f.load(0, i)
if MODE == 'word':
    L = f.and_(w, M7)
    nd = f.and_(f.or_(f.add(f.xor(L, 0x30 * K), 0x76 * K), w), H)
    D = f.shr(f.xor(nd, H), 7)
    dd = f.and_(L, f.mul(D, 0x0f))
    a = f.mul(dd, 0x0a01)
    Gp = f.and_(D, f.shr(D, 8))
    ag = f.and_(a, f.mul(Gp, 0xff))
    vE = f.add(f.and_(a, E16), f.mul(f.shl(f.and_(ag, E16), 16), 100))
    vO = f.add(f.and_(f.shr(a, 8), E16), f.mul(f.shl(f.and_(f.shr(ag, 8), E16), 16), 100))
    End = f.and_(D, f.xor(f.shr(D, 8), K))            # digit lane whose next lane is not a digit (lane 7: next lane = 0)
    sE = f.and_(vE, f.mul(f.and_(End, E16), 0xffff))
    sO = f.and_(vO, f.mul(f.and_(f.shr(End, 8), E16), 0xffff))
    run5 = f.and_(f.and_(D, f.shr(D, 8)), f.and_(f.shr(D, 16), f.and_(f.shr(D, 24), f.shr(D, 32))))
    tot = f.shr(f.mul(f.add(sE, sO), 0x0001000100010001), 48)
    f.if_(f.eq(run5, 0))
    f.set(2, f.add(f.get(2), tot))
    f.else_()
    f.set(2, f.add(f.get(2), 1 << 40))
    f.end()
elif MODE == 'byte':
    # reference-style scalar: per byte state machine over the word (v, len); same semantics per word
    f.set(3, 0); f.set(4, 0); f.set(5, 0)   # v, len, wordsum
    for k in range(8):
        byte = f.and_(f.shr(w, 8 * k), 255)
        d = f.sub(byte, 48)
        isd = f.lt(f.cast(f.lt(9, d)), 1) if False else None
        # digit iff (unsigned) d < 10
        dm = f.emit("CmpLtU", "maskx1", d, 10)
        f.if_(dm)
        f.set(3, f.add(f.mul(f.get(3), 10), d)); f.set(4, f.add(f.get(4), 1))
        f.else_()
        f.set(5, f.add(f.get(5), f.get(3))); f.set(3, 0); f.set(4, 0)
        f.end()
    f.set(5, f.add(f.get(5), f.get(3)))
    f.set(2, f.add(f.get(2), f.get(5)))
else:
    f.set(2, f.add(f.get(2), w))
f.set(1, f.add(i, 1))
f.br(0)
f.end(); f.end()
f.end(f.get(2), 1)
txt, lb = module([f], 0, sym="s1_index")
open(NAME + ".rls", "w").write(txt)
