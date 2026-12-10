# v0: per-word byte-domain baseline.  Exact simple classification, slow-path escapes, bit-by-bit extraction loop.
import sys; sys.path.insert(0, '.')
from rg import *

M7 = 0x7f7f7f7f7f7f7f7f; H = s64(0x8080808080808080); ONES = 0x0101010101010101
def rep(b): return int.from_bytes(bytes([b]) * 8, 'little')

f = Fn(0, 1)   # entry: (len) -> count
LB = None
# locals: 0 len, 1 i (word), 2 n (out count), 3 cc (in-string carry mask all-ones/0), 4 esc carry, 5 scalar-prev (hibit of lane0), 6 nw
len_ = f.get(0)
nw = f.shr(f.add(len_, 7), 3)
f.set(6, nw)
f.set(1, 0); f.set(2, 0); f.set(3, 0); f.set(4, 0); f.set(5, 0)
f.block()
f.loop("PROOF_LB")
i = f.get(1)
nwv = f.get(6)
f.brif(f.mnot(f.lt(i, nwv)), 1)
w = f.load(0, i)
L = f.and_(w, M7)
def nonmatch(c):   # hibit set where byte != c   (exact)
    return f.or_(f.add(f.xor(L, rep(c)), M7), w)
nq = nonmatch(0x22)
nb = nonmatch(0x5c)
# structural: exact per char (v0 simple)
ns = None
for c in (0x2c, 0x3a, 0x5b, 0x5d, 0x7b, 0x7d):
    t = nonmatch(c)
    ns = t if ns is None else f.and_(ns, t)
# non-ws: L >= 0x21 (bytes with hibit ignored; >=0x80 only inside strings)
nw_l = f.add(L, rep(0x5f))
Q = f.and_(f.not_(nq), H)
Bm = f.and_(f.not_(nb), H)
esc = f.get(4)
# slow path if any backslash or esc carry -> compute Qr exactly byte by byte
anyb = f.or_(Bm, esc)
f.set(7, Q)  # local 7 holds Qr
f.set(4, 0) if False else None
isslow = f.mnot(f.eq(anyb, 0))
f.if_(isslow)
# byte loop (unrolled 8 times): carry in local 4
for k in range(8):
    byte = f.and_(f.shr(w, 8 * k), 255)
    e = f.get(4)
    isb = f.eq(byte, 0x5c)
    isq = f.eq(byte, 0x22)
    # escaped = e (this byte is escaped)
    # new carry = (!e) & isb
    ec = f.eq(e, 0)
    nbk = f.cast(f.mand(ec, isb))
    f.set(4, nbk)
    # quote kept if !e and isq : lane bit
    qk = f.cast(f.mand(ec, isq))
    q = f.shl(qk, 8 * k + 7)
    # accumulate into local 8
    if k == 0: f.set(8, q)
    else: f.set(8, f.or_(f.get(8), q))
f.set(7, f.get(8))
f.end()
Qr = f.get(7)
# prefix xor of lanes
p = Qr
p = f.xor(p, f.shl(p, 8)); p = f.xor(p, f.shl(p, 16)); p = f.xor(p, f.shl(p, 32))
cc = f.get(3)
P = f.xor(p, cc)
f.set(3, f.sar(P, 63))
# scalar lanes: nonws & nonstruct & nonquote
S = f.and_(f.not_(ns), H)
SC = f.and_(f.and_(nw_l, ns), nq)
scp = f.get(5)
prev = f.or_(f.shl(SC, 8), scp)
start = f.and_(SC, f.not_(prev))
f.set(5, f.shr(SC, 56))
R = f.or_(f.and_(f.or_(S, start), f.not_(P)), f.and_(Qr, P))
R = f.and_(R, H)
# extraction
f.set(9, R)
base = f.shl(i, 3)
f.set(10, base)
f.block()
f.loop("PROOF_LB")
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
res = f.get(2)
f.end(res, 1)

txt, lb = module([f], 0, sym="s1_index")
open("v0.rls", "w").write(txt)
