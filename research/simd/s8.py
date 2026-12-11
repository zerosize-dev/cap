#!/usr/bin/env python3
# s2.py OUT.rls: ceiling probe for a fused SIMD design.  Stage 1 as s1.py (per 64-byte block masks),
# then the block's events are consumed in place (no index array): strings -> (start,len) records,
# containers -> start/end records with backpatch, scalars -> a record with their offset.  No
# validation, no number conversion.  Returns tape words.
import sys
DATA = [l for l in open('../../src/cap.rls') if l.startswith('data seg 0 ') or l.startswith('data seg 1 ')]
from rb import B
OPS = int.from_bytes(b'{}[]:,,,', 'little')
WS = int.from_bytes(b' \t\n\r   ', 'little')
EVEN = 0x5555555555555555
b = B(0, 'z')
b.declare('L', 'off', 't', 'pe', 'pin', 'psc', 'end', 'ev', 'sst', 'd', 'lim', 'p', 'c', 'x', 'qm', 'nb', 'ib', 'nf', 'W', 'q', 'ec', 'bits', 'aux', 'v', 'tq')
BRK = int.from_bytes(b'{}[]{}[]', 'little')
G, S = b.get, b.set
def mask(op, off, c, slot=0):
    return b.emit(op.lower(), op, 'i64x1', a=slot, b=b._a(off), c=b._a(c))
S('off', 0); S('t', 0); S('pe', 0); S('pin', 0); S('psc', 0); S('sst', -1); S('d', 0)
S('lim', b.sub(b.rlen(0), 64))
S('end', b.sub(b.add(G('L'), 63), 64))
with b.if_(b.gt(G('end'), G('lim'))):
    S('end', G('lim'))

D8 = 0x3030303030303030
def nondig(t):   # t = word ^ '0'*8 -> high bit of each byte that is not a digit
    return b.band(b.bor(b.add(t, 0x7676767676767676), t), 0x8080808080808080)
def conv8(t):    # 8 digit values (memory order, first = most significant) -> integer
    t = b.band(b.shr(b.mul(t, 0xA01), 8), 0x00FF00FF00FF00FF)
    t = b.band(b.shr(b.mul(t, 0x640001), 16), 0x0000FFFF0000FFFF)
    return b.shr(b.mul(t, 0x271000000001), 32)
def ld8(p, d=0): return b.emit('bl', 'ByteLoad64', 'i64x1', a=0, b=b._a(p), c=b._a(d))
def cdl(seg, off): return b.emit('cdl', 'ConstDataLoad', 'i64x1', a=seg, b=b._a(off))
def bail(code): b.ret(-code)
DELIM_LO = (1 << 9) | (1 << 10) | (1 << 13) | (1 << 32) | (1 << 44)
DELIM_HI = (1 << (93 - 64)) | (1 << (125 - 64))
def put(w0, w1):
    t = G('t')
    b.store(2, t, w0)
    b.store(2, b.add(t, 1), w1)
    S('t', b.add(t, 2))
def delim_ok(c):  # c is a delimiter byte that may follow a scalar
    lo = b.shr(DELIM_LO, c)                      # shrx masks the count to 6 bits
    hi = b.shr(DELIM_HI, c)
    pick = b.emit('sel', 'BitAnd', 'i64x1', a=b.cast(b.ltu(c, 64)), b=b.k(1))
    v = b.bor(b.band(lo, b.sub(0, pick)), b.band(hi, b.sub(pick, 1)))
    return b.eq(b.band(v, 1), 1)
def scalar(p, c):
    with b.block('SC'):
        # literals
        with b.if_(b.eq(c, 116)):   # t
            w = ld8(p)
            with b.if_(b.mnot(b.eq(b.band(w, 0xFFFFFFFF), int.from_bytes(b'true', 'little')))): bail(10)
            with b.if_(b.mnot(delim_ok(b.band(b.shr(w, 32), 255)))): bail(11)
            put(b.bor(8 << 56, 1), 0); b.br('SC')
        with b.if_(b.eq(c, 102)):   # f
            w = ld8(p)
            with b.if_(b.mnot(b.eq(b.band(w, 0xFFFFFFFFFF), int.from_bytes(b'false', 'little')))): bail(12)
            with b.if_(b.mnot(delim_ok(b.band(b.shr(w, 40), 255)))): bail(13)
            put(8 << 56, 0); b.br('SC')
        with b.if_(b.eq(c, 110)):   # n
            w = ld8(p)
            with b.if_(b.mnot(b.eq(b.band(w, 0xFFFFFFFF), int.from_bytes(b'null', 'little')))): bail(14)
            with b.if_(b.mnot(delim_ok(b.band(b.shr(w, 32), 255)))): bail(15)
            put(9 << 56, 0); b.br('SC')
        # number: -?int(.frac)?, <= 19 significant digits, no exponent (else bail)
        S('nb', b.cast(b.eq(c, 45)))
        s0 = b.add(p, G('nb'))
        w0 = ld8(s0)
        t0 = b.bxor(w0, D8)
        S('ib', b.shr(b.emit('tz', 'Tzcnt', 'i64x1', a=nondig(t0), b=0), 3))   # int digit count 0..8
        n0 = G('ib')
        with b.if_(b.mor(b.eq(n0, 0), b.eq(n0, 8))): bail(20)
        with b.if_(b.mand(b.gt(n0, 1), b.eq(b.band(w0, 255), 48))): bail(21)   # leading zero
        S('v', conv8(b.shl(t0, b.sub(64, b.shl(n0, 3)))))
        S('ec', b.band(b.shr(w0, b.shl(n0, 3)), 255))
        S('nf', 0)
        with b.if_(b.eq(G('ec'), 46)):   # '.'
            f = b.add(b.add(s0, G('ib')), 1)
            w1 = ld8(f)
            t1 = b.bxor(w1, D8)
            n1 = b.shr(b.emit('tz', 'Tzcnt', 'i64x1', a=nondig(t1), b=0), 3)
            S('nf', n1)
            with b.if_(b.eq(G('nf'), 0)): bail(22)
            with b.block('FR'):
                with b.if_(b.eq(G('nf'), 8)):
                    f2 = b.add(b.add(s0, G('ib')), 9)
                    w2 = ld8(f2)
                    t2 = b.bxor(w2, D8)
                    n2 = b.shr(b.emit('tz', 'Tzcnt', 'i64x1', a=nondig(t2), b=0), 3)
                    S('aux', n2)
                    with b.if_(b.eq(G('aux'), 8)): bail(23)
                    n2 = G('aux')
                    lo = conv8(b.shl(b.shl(t2, b.sub(63, b.shl(n2, 3))), 1))
                    hi = b.mul(conv8(t1), cdl(1, b.shl(n2, 3)))
                    S('v', b.add(b.mul(G('v'), cdl(1, b.shl(b.add(n2, 8), 3))), b.add(hi, lo)))
                    S('nf', b.add(n2, 8))
                    S('ec', b.band(b.shr(w2, b.shl(n2, 3)), 255))
                    b.br('FR')
                # nf in 1..7
                nfv = G('nf')
                S('v', b.add(b.mul(G('v'), cdl(1, b.shl(nfv, 3))), conv8(b.shl(t1, b.sub(64, b.shl(nfv, 3))))))
                S('ec', b.band(b.shr(w1, b.shl(nfv, 3)), 255))
        with b.if_(b.mnot(delim_ok(G('ec')))): bail(24)    # e, E, garbage
        with b.if_(b.gt(b.add(G('ib'), G('nf')), 19)): bail(25)
        W = G('v')
        with b.if_(b.eq(G('nf'), 0)):    # integer
            with b.if_(b.mand(b.eq(W, 0), b.eq(G('nb'), 1))):
                put(b.bor(b.bor(7 << 56, 2 << 48), p), 1 << 63); b.br('SC')
            iv = b.sub(b.bxor(W, b.sub(0, G('nb'))), b.sub(0, G('nb')))   # neg ? -W : W
            put(b.bor(7 << 56, p), iv); b.br('SC')
        S('q', b.sub(0, G('nf')))
        sign = b.shl(G('nb'), 63)
        with b.if_(b.mand(b.ltu(W, 1 << 53), b.lt(G('nf'), 19))):
            d = b.fop('Div', b.fcast(W), b.fcast(cdl(1, b.shl(G('nf'), 3))))
            put(b.bor(b.bor(7 << 56, 2 << 48), p), b.bor(b.emit('bf', 'BitsF64', 'i64x1', a=d, b=0), sign)); b.br('SC')
        with b.if_(b.eq(W, 0)):
            put(b.bor(b.bor(7 << 56, 2 << 48), p), sign); b.br('SC')
        # Eisel-Lemire
        lz = b.emit('lz', 'Lzcnt', 'i64x1', a=W, b=0)
        S('aux', lz)
        wn = b.shl(W, G('aux'))
        S('W', wn)
        off = b.shl(b.add(G('q'), 342), 4)
        thi = cdl(0, off)
        S('bits', b.mul(G('W'), thi))                      # fl
        S('tq', b.emit('mh', 'MulHiU', 'i64x1', a=G('W'), b=thi))   # fh
        with b.if_(b.eq(b.band(G('tq'), 511), 511)):
            sp = b.emit('mh', 'MulHiU', 'i64x1', a=G('W'), b=cdl(0, b.add(off, 8)))
            S('bits', b.add(G('bits'), sp))
            with b.if_(b.ltu(G('bits'), sp)):
                S('tq', b.add(G('tq'), 1))
        fh = G('tq')
        upper = b.shr(fh, 63)
        mant = b.shr(fh, b.add(upper, 9))
        pw = b.sub(b.add(b.add(b.emit('sar', 'ShrS', 'i64x1', a=b.mul(G('q'), 217706), b=b.k(16)), 1086), upper), G('aux'))
        S('v', mant); S('ib', pw)
        with b.if_(b.lt(G('ib'), 1)): bail(31)
        with b.if_(b.mand(b.ltu(G('bits'), 2), b.mand(b.mnot(b.lt(G('q'), -4)), b.eq(b.band(G('v'), 3), 1)))): bail(32)
        m = G('v')
        S('v', b.shr(b.add(m, b.band(m, 1)), 1))
        with b.if_(b.mnot(b.ltu(G('v'), 1 << 53))):
            S('v', 1 << 52); S('ib', b.add(G('ib'), 1))
        with b.if_(b.mnot(b.lt(G('ib'), 2047))): bail(33)
        bits = b.bor(b.band(G('v'), (1 << 52) - 1), b.shl(G('ib'), 52))
        put(b.bor(b.bor(7 << 56, 2 << 48), p), b.bor(bits, sign))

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
                    scalar(G('p'), c)
                b.br('XL')
        S('off', b.add(G('off'), 64))
        b.br('LP')
b.finish(G('t'))
hdr = open('s1.py').read().split("hdr = '''")[1].split("'''")[0].replace('hi=64 witness', 'hi=128 witness').replace('target=0 lo=0 hi=33554432 witness=i64:plain', 'target=0 lo=0 hi=268435456 witness=u8:plain')
hdr += ''.join(DATA)
open(sys.argv[1], 'w').write(hdr + b.text() + '\noutput $fn_0\n')
