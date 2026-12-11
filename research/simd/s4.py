#!/usr/bin/env python3
# s2.py OUT.rls: ceiling probe for a fused SIMD design.  Stage 1 as s1.py (per 64-byte block masks),
# then the block's events are consumed in place (no index array): strings -> (start,len) records,
# containers -> start/end records with backpatch, scalars -> a record with their offset.  No
# validation, no number conversion.  Returns tape words.
import sys
from rb import B
OPS = int.from_bytes(b'{}[]:,,,', 'little')
WS = int.from_bytes(b' \t\n\r   ', 'little')
EVEN = 0x5555555555555555
b = B(0, 'z')
b.declare('L', 'off', 't', 'pe', 'pin', 'psc', 'end', 'ev', 'sst', 'd', 'lim', 'p', 'c', 'x', 'qm')
BRK = int.from_bytes(b'{}[]{}[]', 'little')
G, S = b.get, b.set
def mask(op, off, c, slot=0):
    return b.emit(op.lower(), op, 'i64x1', a=slot, b=b._a(off), c=b._a(c))
S('off', 0); S('t', 0); S('pe', 0); S('pin', 0); S('psc', 0); S('sst', -1); S('d', 0)
S('lim', b.sub(b.rlen(0), 64))
S('end', b.sub(b.add(G('L'), 63), 64))
with b.if_(b.gt(G('end'), G('lim'))):
    S('end', G('lim'))
with b.block('B'):
    with b.loop('LP', proof=8):
        b.brif(b.gt(G('off'), G('end')), 'B')
        off = G('off')
        q = mask('ByteEqMask64', off, 34)
        bs = mask('ByteEqMask64', off, 92)
        S('ev', 0)
        with b.if_(b.mnot(b.eq(b.bor(bs, G('pe')), 0))):
            pe = G('pe')
            bsl = b.band(bs, b.bnot(pe))
            fol = b.bor(b.shl(bsl, 1), pe)
            odd = b.band(b.band(bsl, b.bnot(EVEN)), b.bnot(fol))
            sm = b.add(odd, bsl)
            S('pe', b.cast(b.ltu(sm, odd)))
            S('ev', b.band(b.bxor(EVEN, b.shl(sm, 1)), fol))
        quote = b.band(q, b.bnot(G('ev')))
        ins = b.bxor(b.emit('clmul', 'Clmul', 'i64x1', a=quote, b=b.k(-1)), G('pin'))
        S('pin', b.emit('sar', 'ShrS', 'i64x1', a=ins, b=b.k(63)))
        ops = mask('ByteSetMask64', off, OPS)
        ws = mask('ByteSetMask64', off, WS)
        sc = b.bnot(b.bor(b.bor(ops, ws), q))
        fol = b.bor(b.shl(sc, 1), G('psc'))
        S('psc', b.shr(sc, 63))
        st = b.band(sc, b.bnot(fol))
        brk = mask('ByteSetMask64', off, BRK)
        S('qm', quote)
        S('ev', b.bor(b.band(b.bor(brk, st), b.bnot(ins)), b.band(quote, ins)))   # opening quotes only
        with b.if_(b.gt(G('sst'), -1)):   # string open from an earlier block
            with b.if_(b.mnot(b.eq(G('qm'), 0))):
                qq = G('qm')
                low = b.band(qq, b.sub(0, qq))
                e = b.add(G('off'), b.emit('tz', 'Tzcnt', 'i64x1', a=qq, b=0))
                t = G('t')
                b.store(2, t, b.bor(6 << 56, b.add(G('sst'), 1)))
                b.store(2, b.add(t, 1), b.sub(b.sub(e, G('sst')), 1))
                S('t', b.add(t, 2)); S('sst', -1)
                S('qm', b.bxor(G('qm'), low))
        with b.block('XB'):
            with b.loop('XL', proof=9):
                b.brif(b.eq(G('ev'), 0), 'XB')
                e = G('ev')
                S('p', b.add(G('off'), b.emit('tz', 'Tzcnt', 'i64x1', a=e, b=0)))
                S('ev', b.band(e, b.sub(e, 1)))
                with b.block('N'):
                    p = G('p')
                    S('c', b.emit('c8', 'Cast', 'i64x1', a=b.emit('ldb', 'RegionLoad', 'u8x1', a=0, b=b._a(p)), b=0))
                    c = G('c')
                    with b.if_(b.eq(c, 34)):
                        rel = b.band(G('p'), 63)
                        # closing quote: next quote bit above rel
                        rest = b.band(G('qm'), b.bxor(b.sub(b.shl(2, rel), 1), -1))
                        S('x', rest)
                        with b.if_(b.eq(G('x'), 0)):
                            S('sst', G('p')); S('qm', 0); b.br('N')
                        x = G('x')
                        low = b.band(x, b.sub(0, x))
                        S('qm', b.bxor(G('qm'), low))
                        S('qm', b.bxor(G('qm'), b.shl(1, rel)))
                        S('ev', b.band(G('ev'), b.bxor(low, -1)))
                        e = b.add(G('off'), b.emit('tz', 'Tzcnt', 'i64x1', a=x, b=0))
                        t = G('t')
                        b.store(2, t, b.bor(6 << 56, b.add(G('p'), 1)))
                        b.store(2, b.add(t, 1), b.sub(b.sub(e, G('p')), 1))
                        S('t', b.add(t, 2))
                        b.br('N')
                    with b.if_(b.eq(b.bor(c, 32), 123)):  # '{' or '['
                        t = G('t')
                        b.store(1, G('d'), t)
                        S('d', b.add(G('d'), 1))
                        b.store(2, t, b.shl(b.sub(4, b.shr(c, 4)), 56))
                        b.store(2, b.add(t, 1), 0)
                        S('t', b.add(t, 2)); b.br('N')
                    with b.if_(b.eq(b.bor(c, 32), 125)):  # '}' or ']'
                        S('d', b.sub(G('d'), 1))
                        S('x', b.load(1, G('d')))
                        t = G('t')
                        b.store(2, t, b.bor(b.shl(b.sub(5, b.shr(c, 4)), 56), G('x')))
                        b.store(2, b.add(t, 1), 0)
                        x = G('x')
                        b.store(2, x, b.bor(b.load(2, x), t))
                        S('t', b.add(t, 2)); b.br('N')
                    t = G('t')
                    b.store(2, t, b.bor(7 << 56, G('p')))
                    b.store(2, b.add(t, 1), 0)
                    S('t', b.add(t, 2))
                b.br('XL')
        S('off', b.add(G('off'), 64))
        b.br('LP')
b.finish(G('t'))
hdr = open('s1.py').read().split("hdr = '''")[1].split("'''")[0].replace('hi=64 witness', 'hi=128 witness').replace('target=0 lo=0 hi=33554432 witness=i64:plain', 'target=0 lo=0 hi=268435456 witness=u8:plain')
open(sys.argv[1], 'w').write(hdr + b.text() + '\noutput $fn_0\n')
