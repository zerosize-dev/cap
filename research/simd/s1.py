#!/usr/bin/env python3
# s1.py OUT.rls [mode=pos|cls]: stage-1 rung with the vendored Rul byte-SIMD ops.
# Per 64-byte block: quote/backslash masks, simdjson escape scanner, in-string via clmul prefix-xor,
# operator / whitespace sets, scalar starts; events = (ops | scalar starts) outside strings | real quotes
# (both quotes, so string length needs no scan).  mode=pos writes event byte positions to the tape
# (8 unconditional stores per step + popcnt), mode=cls only counts.  Returns #events.
import sys
from rb import B
mode = 'pos'
for a in sys.argv[2:]:
    k, v = a.split('='); mode = v if k == 'mode' else mode
OPS = int.from_bytes(b'{}[]:,,,', 'little')
WS = int.from_bytes(b' \t\n\r   ', 'little')
EVEN = 0x5555555555555555

b = B(0, 'z')
b.declare('L', 'off', 'n', 'pe', 'pin', 'psc', 'end', 'ev', 'i', 'cnt', 'lim')
G, S = b.get, b.set
def mask(op, off, c, slot=0):
    return b.emit(op.lower(), op, 'i64x1', a=slot, b=b._a(off), c=b._a(c))
S('off', 0); S('n', 0); S('pe', 0); S('pin', 0); S('psc', 0)
# full blocks only inside the src region (rung: the < 64-byte tail is ignored)
S('lim', b.sub(b.shl(b.rlen(0), 3), 64))
S('end', b.sub(b.add(G('L'), 63), 64))
with b.if_(b.gt(G('end'), G('lim'))):
    S('end', G('lim'))
with b.block('B'):
    with b.loop('LP', proof=8):
        b.brif(b.gt(G('off'), G('end')), 'B')
        off = G('off')
        q = mask('ByteEqMask64', off, 34)
        bs = mask('ByteEqMask64', off, 92)
        S('ev', 0)   # ev used as 'escaped' scratch first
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
        S('ev', b.bor(b.band(b.bor(ops, st), b.bnot(ins)), quote))
        if mode == 'cls':
            S('n', b.add(G('n'), b.emit('pc', 'Popcnt', 'i64x1', a=G('ev'), b=0)))
        else:
            S('cnt', b.emit('pc', 'Popcnt', 'i64x1', a=G('ev'), b=0))
            with b.if_(b.mnot(b.eq(G('cnt'), 0))):
                def eight():
                    for _ in range(8):
                        e = G('ev')
                        b.store(2, G('n'), b.add(G('off'), b.emit('tz', 'Tzcnt', 'i64x1', a=e, b=0)))
                        S('n', b.add(G('n'), 1))
                        S('ev', b.band(e, b.sub(e, 1)))
                S('i', b.add(G('n'), G('cnt')))
                eight()
                with b.if_(b.gt(G('cnt'), 8)):
                    eight()
                    with b.if_(b.gt(G('cnt'), 16)):
                        with b.block('XB'):
                            with b.loop('XL', proof=9):
                                b.brif(b.eq(G('ev'), 0), 'XB')
                                e = G('ev')
                                b.store(2, G('n'), b.add(G('off'), b.emit('tz', 'Tzcnt', 'i64x1', a=e, b=0)))
                                S('n', b.add(G('n'), 1))
                                S('ev', b.band(e, b.sub(e, 1)))
                                b.br('XL')
                S('n', G('i'))
        S('off', b.add(G('off'), 64))
        b.br('LP')
b.finish(G('n'))
hdr = '''cap NONE

export region s.src 0
export region s.stack 1
export region s.tape 2
export func s::run 0
c_export 0 func=0 sym="fl" params=buf_ro(0),buf_mut(1),buf_mut(2),i64 ret=i64

proof 1 rule=region_decl target=0 lo=0 hi=33554432 witness=i64:plain
proof 2 rule=region_decl target=1 lo=0 hi=33554432 witness=i64:plain
proof 3 rule=region_decl target=2 lo=0 hi=33554432 witness=i64:plain
proof 4 rule=func_sig target=0 lo=1 hi=i64 witness=i64
proof 5 rule=func_region_effect func=0 slot=0 pre=leased post=leased
proof 6 rule=func_region_effect func=0 slot=1 pre=owned post=owned
proof 7 rule=func_region_effect func=0 slot=2 pre=owned post=owned
proof 8 rule=loop_bound target=0 lo=0 hi=1000000 witness=0
proof 9 rule=loop_bound target=0 lo=0 hi=64 witness=0

'''
open(sys.argv[1], 'w').write(hdr + b.text() + '\noutput $fn_0\n')
