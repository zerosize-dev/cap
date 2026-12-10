# v1: per-word byte-domain, streamlined classification (range/mask tricks), knobs via argv/env
import sys, os; sys.path.insert(0, '.')
from rg import *
M7 = 0x7f7f7f7f7f7f7f7f; H = s64(0x8080808080808080); ONES = 0x0101010101010101
def rep(b): return int.from_bytes(bytes([b]) * 8, 'little')
OPT = dict(a.split('=') for a in sys.argv[2:])
NAME = sys.argv[1]
SCAL = int(OPT.get('scal', 1))
QONLY = int(OPT.get('qonly', 0))   # index only opening quotes (+ closing quotes if qonly=2)          # emit scalar starts
EXTRACT = OPT.get('extract', 'loop')     # loop | two | none
f = Fn(0, 1); f.constmode = OPT.get("cm", "imm")
len_ = f.get(0)
nw = f.shr(f.add(len_, 7), 3)
f.set(6, nw)
f.set(1, 0); f.set(2, 0); f.set(3, 0); f.set(4, 0); f.set(5, 0)
f.block(); f.loop("PROOF_LB")
i = f.get(1)
f.brif(f.mnot(f.lt(i, f.get(6))), 1)
w = f.load(0, i)
L = f.and_(w, M7)
nq = f.or_(f.add(f.xor(L, rep(0x22)), M7), w)
# backslash any (superset: ignores bit 7)
bb = f.add(f.xor(L, rep(0x5c)), M7)
esc = f.get(4)
needslow = f.mnot(f.eq(f.or_(f.xor(f.and_(bb, H), H), esc), 0))
# structural: 5-group  ':' '[' ']' '{' '}'   (b & 0x1f) >= 26   and ',' exact
if not QONLY:
    s5 = f.add(f.and_(w, rep(0x1f)), rep(0x80 - 26))
    cm = f.sub(rep(0x80), f.xor(f.and_(w, rep(0x4f)), rep(0x0c)))
if not QONLY:
    S = f.or_(s5, cm)
    nwl = f.add(L, rep(0x5f))
Qm = f.xor(nq, -1)
f.set(7, Qm)
f.if_(needslow)
# slow path: exact byte loop computing Qr lanes (hibit) and esc carry
for k in range(8):
    byte = f.and_(f.shr(w, 8 * k), 255)
    e = f.get(4)
    ec = f.eq(e, 0)
    f.set(4, f.cast(f.mand(ec, f.eq(byte, 0x5c))))
    q = f.shl(f.cast(f.mand(ec, f.eq(byte, 0x22))), 8 * k + 7)
    f.set(8, q if k == 0 else f.or_(f.get(8), q))
f.set(7, f.get(8))
f.end()
Q = f.get(7)
PAR = OPT.get('par', 'xor')
if PAR == 'xor':
    p = Q
    p = f.xor(p, f.shl(p, 8)); p = f.xor(p, f.shl(p, 16)); p = f.xor(p, f.shl(p, 32))
    P = f.xor(p, f.get(3))
elif PAR == 'mul':      # prefix count by multiply (identity A): lane-i parity -> bit 7
    t = f.mul(f.shr(f.and_(Q, H), 7), ONES)
    P = f.xor(f.shl(t, 7), f.get(3))
elif PAR == 'mulc':     # carry folded in the multiply operand (c in {0,1}); carry = total count & 1
    t = f.mul(f.add(f.shr(f.and_(Q, H), 7), f.get(3)), ONES)
    P = f.shl(t, 7)
if PAR == 'mulc': f.set(3, f.and_(f.shr(t, 56), 1))
else: f.set(3, f.sar(P, 63))
if SCAL and not QONLY:
    SC = f.xor(f.and_(nwl, nq), S)
    prev = f.or_(f.shl(SC, 8), f.get(5))
    start = f.and_(SC, f.not_(prev))
    f.set(5, f.shr(SC, 56))
    X = f.or_(S, start)
elif not QONLY:
    X = S
else:
    X = 0
if QONLY: R = 0
else: R = f.and_(f.and_(f.or_(X, Q), f.xor(P, nq)), H)
if QONLY == 1: R = f.and_(f.and_(Q, P), H)
if QONLY == 2: R = f.and_(Q, H)
base = f.shl(i, 3)
if EXTRACT == 'none':
    # count only: n += popcount lanes
    cnt = f.shr(f.mul(f.shr(R, 7), ONES), 56)
    f.set(2, f.add(f.get(2), cnt))
elif EXTRACT == 'two':
    cnt = f.shr(f.mul(f.shr(R, 7), ONES), 56)
    n = f.get(2)
    iso1 = f.and_(R, f.neg(R)); R1 = f.xor(R, iso1)
    iso2 = f.and_(R1, f.neg(R1)); R2 = f.xor(R1, iso2)
    ix = lambda iso: f.shr(f.mul(f.shr(iso, 7), 0x0001020304050607), 56)
    f.store(2, n, f.add(base, ix(iso1)))
    n1 = f.add(n, 1)
    f.store(2, n1, f.add(base, ix(iso2)))
    f.set(2, f.add(n, f.cast(f.lt(0, cnt))) ) if False else None
    c2 = f.cast(f.lt(0, cnt)); c3 = f.cast(f.lt(1, cnt))
    f.set(2, f.add(n, f.add(c2, c3)))
    f.set(9, R2); f.set(10, base)
    f.if_(f.lt(2, cnt))
    f.block(); f.loop("PROOF_LB")
    r = f.get(9)
    f.brif(f.eq(r, 0), 1)
    iso = f.and_(r, f.neg(r))
    idx = f.shr(f.mul(f.shr(iso, 7), 0x0001020304050607), 56)
    n = f.get(2)
    f.store(2, n, f.add(f.get(10), idx))
    f.set(2, f.add(n, 1))
    f.set(9, f.xor(r, iso))
    f.br(0)
    f.end(); f.end()
    f.end()
elif EXTRACT == 'scat8':
    f01 = f.shr(R, 7)
    Pc = f.mul(f01, ONES)
    Pex = f.sub(Pc, f01)
    n = f.get(2)
    for k in range(8):
        slot = f.add(n, f.and_(f.shr(Pex, 8 * k), 255) if k else f.and_(Pex, 255))
        f.store(2, slot, f.add(base, k))
    f.set(2, f.add(n, f.shr(Pc, 56)))
elif EXTRACT == 'loop':
    f.set(9, R); f.set(10, base)
    f.block(); f.loop("PROOF_LB")
    r = f.get(9)
    f.brif(f.eq(r, 0), 1)
    iso = f.and_(r, f.neg(r))
    idx = f.shr(f.mul(f.shr(iso, 7), 0x0001020304050607), 56)
    n = f.get(2)
    f.store(2, n, f.add(f.get(10), idx))
    f.set(2, f.add(n, 1))
    f.set(9, f.xor(r, iso))
    f.br(0)
    f.end(); f.end()
f.set(1, f.add(i, 1))
f.br(0)
f.end(); f.end()
f.end(f.get(2), 1)
txt, lb = module([f], 0, sym="s1_index")
open(NAME + ".rls", "w").write(txt)
