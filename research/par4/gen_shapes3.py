#!/usr/bin/env python3
# Generator for cap_shapes.rls: core3 + layout-predicted specialized number parsing (func 11).
# usage: gen_shapes.py OUT.rls [opt=val ...]   (assembles into base0.rls like gen_core3.py)
import sys, re, math
from rb import *
import gen_core3f as g3
from gen_core3f import build, build4, build10, replace_func, OPT as OPT3, ESC_SEG, U4_SEG

import os
HERE = os.path.dirname(os.path.abspath(__file__))
PRED = 1600       # predictor state in the stack (par3: must not collide with fragment frames 959..1090 / meta 1104..1440)
g3.PRED = PRED
SS0 = [None]
LUT_SEG = 5
ZM_SEG = 6
BTID = 0
X30 = 0x3030303030303030
X76 = 0x7676767676767676


def make_layouts(opt):
    L = []
    imax = opt.get('imax', 4)
    nmax = opt.get('nmax', 18)
    nmin = opt.get('nmin', 1)
    fmax = opt.get('fmax', 17)
    ints = opt.get('ints', 0)
    for I in range(1, imax + 1):
        for F in range(1, fmax + 1):
            if nmin <= I + F <= nmax:
                L.append(dict(I=I, F=F, z=-1))
    for z in range(0, opt.get('zmax', 2) + 1):
        for F in range(z + 1, fmax + 1):
            if nmin <= 1 + F <= nmax:
                L.append(dict(I=1, F=F, z=z))
    for I in range(1, ints + 1):
        L.append(dict(I=I, F=0, z=-1))
    flt = opt.get('only')
    return L


def build11s(opt, lays):
    """func 11: num_fast(pd, t | neg << 62) -> offset after the number (record t written) or -1.
    Loop-free scanner: the 8-digit windows share one alignment shift and the decimal point is removed from the digit
    stream by a byte merge, so a number needs at most three SWAR digit cascades.  Whatever it does not accept (exponent,
    leading zeros, > 7 integer digits in a decimal, > 15 integer digits, > 19 digits, errors, decimals within 3 words of
    the end of the buffer) goes to parse_number (func 8) exactly like the old function."""
    b = B(11, 'n')
    b.declare('pd', 'targ', 'nzl')
    if lays:
        b.declare('cs', 'ai', 'rv', 'cur', 'nc', 'sc')
    G, S = b.get, b.set
    X30 = 0x3030303030303030
    X76 = 0x7676767676767676
    KT = (1 << 62) - 1
    pd = G('pd')
    targ = G('targ')
    LATE = opt.get('late', 1)
    if LATE:
        neg = b.shr(targ, 62)          # needed early only for the '-0' check
        class _L:
            pass
        def derive():
            tt = b.band(G('targ'), KT)
            ng = b.shr(G('targ'), 62)
            h = b.bor(7 << 56, b.sub(G('pd'), ng))
            return ng, h, b.shl(tt, 1)
    else:
        t = b.band(targ, KT)
        neg = b.shr(targ, 62)
        p0 = b.sub(pd, neg)
        hdr = b.bor(7 << 56, p0)
        t2 = b.shl(t, 1)
        t21 = b.add(t2, 1)

    def cascade(y):
        y1 = b.band(y, 0x0f0f0f0f0f0f0f0f)
        y2 = b.mul(y1, 2561)
        y3 = b.shr(y2, 8)
        y4 = b.band(y3, 0x00ff00ff00ff00ff)
        y5 = b.mul(y4, 6553601)
        y6 = b.shr(y5, 16)
        y7 = b.band(y6, 0x0000ffff0000ffff)
        y8 = b.mul(y7, 42949672960001)
        return b.shr(y8, 32)

    def nondigit(x):
        return b.band(b.bor(b.add(b.band(x, M), X76), x), H)

    def first_k(sp):
        iso = b.band(sp, b.neg(sp))
        return b.shr(b.mul(b.shr(iso, 7), IX), 56)

    def pow10(k):
        return b.emit('pw', 'ConstDataLoad', 'i64x1', a=1, b=b.shl(k, 3))

    def tailpart(x, k):       # value of the k (0..7) digits at the low end of x (x = bytes ^ 0x30)
        return cascade(b.shl(b.shl(x, b.shl(b.sub(7, k), 3)), 8))

    def isE(c):
        return b.eq(b.bor(c, 32), 101)

    def chkE(c):          # exponent after the digits: handled by the generic parser (see 'edef' in parse)
        if not opt.get('edef', 1):
            b.brif(isE(c), 'SL')

    def byte_k(v, k):
        return b.band(b.shr(v, b.shl(k, 3)), 255)

    wi = b.shr(pd, 3)
    sh = b.shl(b.band(pd, 7), 3)
    rs = b.sub(63, sh)

    def win(wa, wb):
        return b.bor(b.shr(wa, sh), b.shl(b.shl(wb, rs), 1))

    def packed(endpos, tc):
        return b.bor(endpos, b.shl(tc, 32)) if opt.get('cn', 1) else endpos

    def upd(ik, fc, zc):
        # the generic code decoded a decimal: update the candidate list (move to front / insert) and the confidence score
        if not lays:
            return
        gate = opt.get('gate', 1)
        HOLD = opt.get('hold', 32)
        with b.block('UPDEND'):
            idx = b.add(b.shl(b.add(b.shl(ik, 5), fc), 3), zc)
            nid = b.cast(b.emit('lid', 'ConstDataLoad', 'u8x1', a=LUT_SEG, b=idx))
            b.brif(b.eq(nid, 0), 'UPDEND')
            cur = b.load(1, PRED)
            S('cur', cur)
            with b.if_(b.eq(cur, 0)):
                hold = b.load(1, PRED + 2)
                with b.if_(b.mnot(b.eq(hold, 0))):
                    b.store(1, PRED + 2, b.sub(hold, 1))
                    b.br('UPDEND')
                S('cur', b.load(1, PRED + 1))
            cur = G('cur')
            c1 = b.band(cur, 255)
            c2 = b.band(b.shr(cur, 8), 255)
            c3 = b.band(cur, 0xff0000)
            sc = b.shr(cur, 24)
            S('nc', b.bor(b.shl(b.band(cur, 0xffff), 8), nid))     # insert at the front (new or c3)
            with b.if_(b.eq(nid, c2)):
                S('nc', b.bor(b.bor(nid, b.shl(c1, 8)), c3))
            with b.if_(b.eq(nid, c1)):
                S('nc', b.band(cur, 0xffffff))
                t_ = b.add(sc, 2)
                S('sc', b.sub(t_, b.mul(b.cast(b.gt(t_, 15)), b.sub(t_, 15))))
                b.else_()
                S('sc', b.sub(b.sub(sc, 3), b.mul(b.cast(b.lt(sc, 3)), b.sub(sc, 3))))
            if gate:
                with b.if_(b.lt(G('sc'), 2)):
                    b.store(1, PRED + 1, b.bor(G('nc'), 3 << 24))
                    b.store(1, PRED, 0)
                    b.store(1, PRED + 2, HOLD)
                    b.else_()
                    b.store(1, PRED, b.bor(G('nc'), b.shl(G('sc'), 24)))
            else:
                b.store(1, PRED, G('nc'))

    def store_int(val, endpos, tc, ik=None):
        s0g = SS0[0]
        if LATE:
            ng, hdr_, t2_ = derive()
        else:
            ng, hdr_, t2_ = neg, hdr, t2
        nm = b.sub(0, ng)
        pay = b.sub(b.bxor(val, nm), nm)
        b.store(2, t2_, hdr_)
        b.store(2, b.add(t2_, 1), pay)
        if lays and opt.get('skip', 1):
            with b.if_(b.mnot(b.eq(s0g, 0))):
                b.store(1, PRED + 1, s0g)       # park the candidate list: attempts are skipped while ints stream by
                b.store(1, PRED, 0)
        b.ret(packed(endpos, tc))

    def conv(wv, ntot, fc, pe, tc, ik=None):
        """decimal w * 10^-fc (ntot digits incl. leading zeros): writes the f64 record, returns pe"""
        def fin(bits, doupd=True):
            if LATE:
                ng, hdr_, t2_ = derive()
            else:
                ng, hdr_, t2_ = neg, hdr, t2
            fv = b.bor(bits, b.shl(ng, 63))
            b.store(2, t2_, b.bor(hdr_, 1 << 49))
            b.store(2, b.add(t2_, 1), fv)
            if doupd and ik is not None and lays:
                upd(ik, fc, b.band(G('nzl'), 7))
            b.ret(packed(pe, tc))
        with b.if_(b.mnot(b.eq(wv, 0))):
            if opt.get('nzl', 1):
                S('nzl', 0)
                with b.if_(lz):
                    # exact number of leading zero digits of the digit stream (first digit is '0': "0.00123")
                    nzf = b.band(b.bor(b.add(b.band(xm0, M), M), xm0), H)
                    S('nzl', first_k(nzf))
                nsig = b.sub(ntot, G('nzl'))
            else:
                nsig = b.sub(ntot, b.cast(lz))
            bm = b.shr(b.mul(b.sub(nsig, 1), 217706), 16)
            cm = b.shr(b.mul(fc, 217706 if opt.get('mut') != 1 else 217000), 16)
            Mx = b.add(b.sub(53, bm), cm)
            with b.if_(b.ltu(Mx, 125)):
                P = b.fcast(b.emit('pw', 'ConstDataLoad', 'i64x1', a=1, b=b.shl(fc, 3)))
                af = b.fcast(b.shl(1, b.shr(Mx, 1)))
                cf = b.fcast(b.shl(1, b.band(Mx, 1)))

                def extract(v):
                    y3 = b.fop('Mul', b.fop('Mul', b.fop('Mul', v, af), af), cf)
                    sv = b.icast(y3)
                    with b.if_(b.ltu(b.sub(sv, 1 << 52), (1 << 58) - (1 << 52))):
                        j = b.emit('j', 'ConstDataLoad', 'i64x1', a=2, b=b.shl(b.shr(sv, 53), 3))
                        mf = b.sub(b.shr(sv, j), 1 << 52)
                        e1 = b.sub(b.add(1075, j), Mx)
                        fin(b.bor(b.shl(e1, 52), mf))
                with b.if_(b.ltu(wv, 1 << 53)):
                    extract(b.fop('Div', b.fcast(wv), P))          # Clinger: both operands exact
                if opt.get('dd', 1):
                    with b.if_(b.ltu(wv, 1000000000000000000)):
                        # double-double: x = (wh + wl) / P = q + (wl - rp) / P with q = wh * (1/P), rp = q*P - wh exact
                        wh = b.fcast(b.band(wv, -128))          # w < 2^60: the high 53 bits, exact
                        wl = b.fcast(b.band(wv, 127))
                        ip = b.fop('Div', b.fk(1.0), P)
                        q = b.fop('Mul', wh, ip)
                        rp = b.fop('Fma', q, P, b.fop('Sub', b.fk(0.0), wh))
                        dd = b.fop('Mul', b.fop('Sub', wl, rp), ip)
                        v1 = b.fop('Fma', dd, b.fk(1.0 + 2.0 ** -44), q)
                        v2 = b.fop('Fma', dd, b.fk(1.0 - 2.0 ** -44), q)
                        with b.if_(b.emit('feq', 'CmpEq', 'maskx1', a=v1, b=(v1 if opt.get('bug') else v2))):
                            extract(v1)
            if opt.get('leaf11', 1):
                b.ret(-2)
            fin(b.call(3, wv, b.sub(0, fc)))
        fin(0, False)

    # ======================= layout-specialized fast path =======================
    def spec_block(s0):
        """entry-level attempts: candidate layout ids (3 bytes of s0, move-to-front list), first hit returns; a miss falls to the
        generic code.  s0 bits 24..26 = confidence score; attempts only while score >= 2 (s0 == 0: list parked by an int)."""
        K = len(lays)
        NC = opt.get('ncand', 3)
        smask = (1 << (8 * NC)) - 1
        gate = opt.get('gate', 1)
        with b.if_(b.mnot(b.ltu(s0, (2 << 24) if gate else 1))):
            with b.block('GEN'):
                b.brif(b.mnot(b.lt(b.add(wi, 3), b.rlen(0))), 'GEN')
                S('cs', b.band(s0, 0xffffff))
                S('ai', 0)
                w2_ = b.load(0, b.add(wi, 2))
                hoist = dict(w=[w0, w1, w2_], u=[u0, win(w1, w2_)])
                with b.block('HIT'):
                    with b.loop('ATT', proof=50):
                        cand = b.band(G('cs'), 255)
                        with b.block('NEXT'):
                            for i in reversed(range(K)):
                                b.emit('blk', 'Block', 'i64x1', a=0, b=0)
                                b.scopes.append(f'B{i}')
                            b.emit('bt', 'BrTable', 'i64x1', a=cand, b=BTID)
                            for i in range(K):
                                b.scopes.pop()
                                b.emit('end', 'End', 'i64x1', a=0, b=0)
                                emit_layout(lays[i], hoist)
                        cs2 = b.shr(G('cs'), 8)
                        S('cs', cs2)
                        S('ai', b.add(G('ai'), 1))
                        b.brif(b.eq(cs2, 0), 'GEN')
                        b.br('ATT')
                # a layout matched: rv holds the packed result; score / move-to-front update of the candidate list
                ai = G('ai')
                HOLD = opt.get('hold', 32)
                with b.if_(b.eq(ai, 0)):
                    if gate:
                        with b.if_(b.ltu(s0, 14 << 24)):
                            b.store(1, PRED, b.add(s0, 2 << 24))
                    b.else_()
                    sc = b.shr(s0, 24)
                    sc1 = b.sub(sc, 1) if gate else 0
                    for j in range(1, NC):
                        with b.if_(b.eq(ai, j)):
                            cj = b.band(b.shr(s0, 8 * j), 255)
                            low = b.shl(b.band(s0, (1 << (8 * j)) - 1), 8)
                            hi = b.band(s0, smask & ~((1 << (8 * (j + 1))) - 1))
                            v = b.bor(b.bor(cj, low), hi) if hi != 0 else b.bor(cj, low)
                            if gate:
                                with b.if_(b.lt(sc1, 2)):
                                    b.store(1, PRED + 1, b.bor(v, 3 << 24))      # confidence lost: park the list, hold attempts
                                    b.store(1, PRED, 0)
                                    b.store(1, PRED + 2, HOLD)
                                    b.else_()
                                    b.store(1, PRED, b.bor(v, b.shl(sc1, 24)))
                            else:
                                b.store(1, PRED, v)
                b.ret(G('rv'))

    def emit_layout(L, hoist):
        I, F, z = L['I'], L['F'], L['z']
        dec = F > 0
        N = I + F
        Ln = I + (1 if dec else 0) + F          # bytes before the terminator
        nwin = (Ln + 1 + 7) // 8
        ws_ = list(hoist['w'])
        u = list(hoist['u'])
        for j in range(len(u), nwin):
            while len(ws_) <= j + 1:
                ws_.append(b.load(0, b.add(wi, len(ws_))))
            u.append(win(ws_[j], ws_[j + 1]))
        u = u[:max(nwin, 1)] if len(u) > nwin else u

        def seg(lo, n):
            j, r = divmod(lo, 8)
            if r == 0:
                return u[j]
            p1 = b.shr(u[j], 8 * r)
            if lo + n > 8 * (j + 1):
                return b.bor(p1, b.shl(u[j + 1], 8 * (8 - r)))
            return p1

        def bytea(q):
            j, r = divmod(q, 8)
            return b.band(b.shr(u[j], 8 * r), 255) if r else b.band(u[j], 255)

        def lowmask(k):
            return (1 << (8 * k)) - 1

        def raw_stream(a, n):
            # n stream digits starting at stream index a, as raw ASCII in the low bytes (garbage above n bytes)
            if not dec or a + n <= I:
                return seg(a, n)
            if a >= I:
                return seg(a + 1, n)
            k = I - a
            return b.bor(b.band(seg(a, k), lowmask(k)), b.shl(seg(a + k + 1, n - k), 8 * k))

        def flags(y, W):
            if W == 8:
                return b.band(b.bor(b.add(y, X76), y), H)
            m = lowmask(W)
            return b.band(b.bor(b.add(y, X76 & m), y), H & m)

        def cas(y, W):
            if W == 1:
                return y
            if W == 2:
                return b.band(b.shr(b.mul(y, 2561), 8), 0xff)
            if W == 4:
                y3 = b.band(b.shr(b.mul(y, 2561), 8), 0x00ff00ff)
                return b.band(b.shr(b.mul(y3, 6553601), 16), 0xffff)
            y3 = b.band(b.shr(b.mul(y, 2561), 8), 0x00ff00ff00ff00ff)
            y5 = b.band(b.shr(b.mul(y3, 6553601), 16), 0x0000ffff0000ffff)
            return b.shr(b.mul(y5, 42949672960001), 32)

        # --- structure checks (cheap, discriminate layouts: dot, terminator, leading zeros) ---
        tc = bytea(Ln)
        if dec:
            if z >= 0:
                # byte0 '0', '.', z zeros, then a nonzero digit
                C = 0x30 | (0x2e << 8)
                for q in range(z):
                    C |= 0x30 << (8 * (2 + q))
                nb_ = 2 + z
                b.brif(b.mnot(b.eq(b.band(b.bxor(u[0], C), lowmask(nb_)), 0)), 'NEXT')
                b.brif(b.eq(bytea(nb_), 48), 'NEXT')
            else:
                b.brif(b.mnot(b.eq(bytea(I), 46)), 'NEXT')
                b.brif(b.eq(bytea(0), 48), 'NEXT')
        else:
            b.brif(b.eq(tc, 46), 'NEXT')
            if I >= 2:
                b.brif(b.eq(bytea(0), 48), 'NEXT')
            else:
                with b.if_(b.eq(bytea(0), 48)):
                    b.brif(b.eq(neg, 1), 'NEXT')
        b.brif(b.ltu(b.sub(tc, 48), 10), 'NEXT')          # terminator must not be a digit
        # --- digits: head chunk of r digits, then full 8-digit chunks ---
        r = N % 8
        nfull = N // 8
        val = None
        if r:
            W = 1 if r == 1 else 2 if r == 2 else 4 if r <= 4 else 8
            raw = raw_stream(0, r)
            zz = b.bxor(raw, X30)
            if W != 8:
                zz = b.shl(zz, 8 * (W - r)) if W != r else zz
                zz = b.band(zz, lowmask(W))
            else:
                zz = b.shl(zz, 8 * (8 - r))
            if W == 1:
                b.brif(b.mnot(b.ltu(zz, 10)), 'NEXT')
            else:
                b.brif(b.mnot(b.eq(flags(zz, W), 0)), 'NEXT')
            val = cas(zz, W)
        for i in range(nfull):
            a = r + 8 * i
            zz = b.bxor(raw_stream(a, 8), X30)
            b.brif(b.mnot(b.eq(flags(zz, 8), 0)), 'NEXT')
            c = cas(zz, 8)
            val = c if val is None else b.add(b.mul(val, 100000000), c)
        wv = val
        pe = b.add(G('pd'), Ln)

        def derive_():
            return derive() if LATE else (neg, hdr, t2)

        if not dec:
            ng, hdr_, t2_ = derive_()
            nm = b.sub(0, ng)
            pay = b.sub(b.bxor(wv, nm), nm)
            b.store(2, t2_, hdr_)
            b.store(2, b.add(t2_, 1), pay)
            S('rv', packed(pe, tc))
            b.br('HIT')
            return

        def fin(bits):
            ng, hdr_, t2_ = derive_()
            fv = b.bor(bits, b.shl(ng, 63))
            b.store(2, t2_, b.bor(hdr_, 1 << 49))
            b.store(2, b.add(t2_, 1), fv)
            S('rv', packed(pe, tc))
            b.br('HIT')

        nsig = N if z < 0 else F - z
        bm = ((nsig - 1) * 217706) >> 16
        cm = (F * 217706) >> 16
        Mx = 53 - bm + cm
        P = float(10 ** F)
        ip = 1.0 / P
        scale = 2.0 ** Mx
        lo_w = 10 ** (nsig - 1)
        hi_w = 10 ** nsig - 1
        sv_lo = (lo_w / 10 ** F) * scale
        sv_hi = (hi_w / 10 ** F) * scale
        provable = (sv_lo >= 2.0 ** 52 + 4) and (sv_hi <= 2.0 ** 58 - 256)

        def extract(v):
            y3 = b.fop('Mul', v, b.fk(scale))
            sv = b.icast(y3)

            def body():
                j = b.emit('j', 'ConstDataLoad', 'i64x1', a=2, b=b.shl(b.shr(sv, 53), 3))
                mf = b.sub(b.shr(sv, j), 1 << 52)
                e1 = b.add(j, 1075 - Mx)
                fin(b.bor(b.shl(e1, 52), mf))
            if provable:
                body()
            else:
                with b.if_(b.ltu(b.sub(sv, 1 << 52), (1 << 58) - (1 << 52))):
                    body()

        clinger = nsig <= 15
        if nsig == 16:
            with b.if_(b.ltu(wv, 1 << 53)):
                extract(b.fop('Div', b.fcast(wv), b.fk(P)))
        elif clinger:
            extract(b.fop('Div', b.fcast(wv), b.fk(P)))
            if provable:
                return
        # double-double (w < 10^18 always here: N <= 18)
        wh = b.fcast(b.band(wv, -128))
        wl = b.fcast(b.band(wv, 127))
        q = b.fop('Mul', wh, b.fk(ip))
        rp = b.fop('Fma', q, b.fk(P), b.fop('Sub', b.fk(0.0), wh))
        dd = b.fop('Mul', b.fop('Sub', wl, rp), b.fk(ip))
        v1 = b.fop('Fma', dd, b.fk(1.0 + 2.0 ** -44), q)
        v2 = b.fop('Fma', dd, b.fk(1.0 - 2.0 ** -44), q)
        with b.if_(b.emit('feq', 'CmpEq', 'maskx1', a=v1, b=v2)):
            extract(v1)
        fin(b.call(3, wv, -F))

    w0 = b.load(0, wi)
    w1 = b.load(0, b.add(wi, 1))
    u0 = win(w0, w1)
    if lays:
        s0 = b.load(1, PRED)
        SS0[0] = s0
        spec_block(s0)
    x0 = b.bxor(u0, X30)
    nd0 = nondigit(x0)
    first = b.band(u0, 255)
    lz = b.eq(first, 48)
    with b.block('SL'):
        with b.if_(b.mnot(b.eq(nd0, 0))):
            k0 = first_k(nd0)
            b.brif(b.eq(k0, 0), 'SL')
            c0 = byte_k(u0, k0)
            with b.if_(b.mnot(b.eq(c0, 46))):
                # ---- integer of k0 (1..7) digits ----
                chkE(c0)
                with b.if_(lz):
                    b.brif(b.mnot(b.eq(k0, 1)), 'SL')
                    b.brif(b.eq(neg, 1), 'SL')
                store_int(cascade(b.shl(x0, b.shl(b.sub(8, k0), 3))), b.add(pd, k0), c0)
            # ---- decimal: k0 integer digits, '.', fraction digits ----
            with b.if_(lz):
                b.brif(b.mnot(b.eq(k0, 1)), 'SL')
            b.brif(b.mnot(b.lt(b.add(wi, 2), b.rlen(0))), 'SL')
            w2 = b.load(0, b.add(wi, 2))
            u1 = win(w1, w2)
            lowm = b.sub(b.shl(1, b.shl(k0, 3)), 1 if opt.get('mut') != 2 else 3)
            m0 = b.bor(b.bor(b.band(u0, lowm), b.band(b.shr(u0, 8), b.bxor(lowm, -1))), b.shl(u1, 56))
            xm0 = b.bxor(m0, X30)
            nm0 = nondigit(xm0)
            if 1:
                with b.if_(b.mnot(b.eq(nm0, 0))):
                    n = first_k(nm0)
                    b.brif(b.mnot(b.lt(k0, n)), 'SL')          # fc = n - k0 >= 1
                    chkE(byte_k(m0, n))
                    conv(cascade(b.shl(xm0, b.shl(b.sub(8, n), 3))), n, b.sub(n, k0), b.add(b.add(pd, n), 1), byte_k(m0, n), k0)
                m1 = b.bor(b.shr(u1, 8), b.shl(b.shr(w2, sh), 56))
                xm1 = b.bxor(m1, X30)
                nm1 = nondigit(xm1)
                with b.if_(b.mnot(b.eq(nm1, 0))):
                    k1 = first_k(nm1)
                    chkE(byte_k(m1, k1))
                    n = b.add(k1, 8)
                    conv(b.add(b.mul(cascade(xm0), pow10(k1)), tailpart(xm1, k1)), n, b.sub(n, k0), b.add(b.add(pd, n), 1), byte_k(m1, k1), k0)
                # 16..19 digits
                b.brif(b.mnot(b.lt(b.add(wi, 3), b.rlen(0))), 'SL')
                w3 = b.load(0, b.add(wi, 3))
                m2 = b.shr(win(w2, w3), 8)
                xm2 = b.bxor(m2, X30)
                nm2 = nondigit(xm2)
                k2 = first_k(nm2)
                b.brif(b.gt(k2, 3 if opt.get('mut') != 3 else 4), 'SL')
                chkE(byte_k(m2, k2))
                n = b.add(k2, 16)
                w16 = b.add(b.mul(cascade(xm0), 100000000), cascade(xm1))
                conv(b.add(b.mul(w16, pow10(k2)), tailpart(xm2, k2)), n, b.sub(n, k0), b.add(b.add(pd, n), 1), byte_k(m2, k2), k0)
            b.br('SL')
        # ---- integers of 8..15 digits ----
        w2 = b.load(0, b.add(wi, 2))
        u1 = win(w1, w2)
        x1 = b.bxor(u1, X30)
        nd1 = nondigit(x1)
        b.brif(b.eq(nd1, 0), 'SL')
        b.brif(lz, 'SL')
        k1 = first_k(nd1)
        term = byte_k(u1, k1)
        b.brif(b.eq(term, 46), 'SL')
        chkE(term)
        store_int(b.add(b.mul(cascade(x0), pow10(k1)), tailpart(x1, k1)), b.add(b.add(pd, 8), k1), term)
    if opt.get('leaf11', 1):
        b.finish(-2)
        return b
    slow = b.call(8, b.sub(G('pd'), b.shr(G('targ'), 62)), b.band(G('targ'), KT))
    if opt.get('cn', 1):
        with b.if_(b.lt(slow, 0)):
            b.ret(slow)
        wsl = b.load(0, b.shr(slow, 3))
        b.ret(b.bor(slow, b.shl(b.band(b.shr(wsl, b.shl(b.band(slow, 7), 3)), 255), 32)))
        b.finish(0)
    else:
        b.finish(slow)
    return b



def lut_bytes(lays):
    K = len(lays)
    t = bytearray(5120)
    for i, L in enumerate(lays):
        idx = ((L['I'] * 32 + L['F']) * 8 + (L['z'] + 1))
        t[idx] = i + 1
    return bytes(t)


OPT = dict(OPT3)
OPT.update(gate=0, nmin=13, ncand=3, skip=1, zmax=0)

def make(opt):
    lays = make_layouts(opt) if opt.get('spec', 1) else []
    if opt.get('only'):
        pass
    K = len(lays)
    if lays:
        opt['_K'] = (8 << 24) if opt.get('gate', 1) else 0
    base = open(HERE + '/base0.rls').read()
    txt = replace_func(base, 12, build(opt).text(), 'cap::parse(len)')
    tab = bytearray(256)
    for ch in b'"\\/bfnrt':
        tab[ch] = 1
    tab[ord('u')] = 2
    m = re.search(r'^data seg 2 hex "[0-9a-f]*"\n', txt, re.M)
    txt = txt[:m.end()] + f'# seg {ESC_SEG}: escape class table (1 simple escape char, 2 = u) for the inline escape check\ndata seg {ESC_SEG} hex "{tab.hex()}"\n' + txt[m.end():]
    t4 = bytearray(32)
    for z in range(5):
        for h in range(4):
            t4[z*4+h] = 0 if (z == 0 and h == 0) or (z == 4 and h != 0) else 1
    m = re.search(r'^data seg %d hex "[0-9a-f]*"\n' % ESC_SEG, txt, re.M)
    txt = txt[:m.end()] + f'# seg {U4_SEG}: 4-byte UTF-8 validity by (lead-0xF0)*4 + ((b1>>4)&3)\ndata seg {U4_SEG} hex "{t4.hex()}"\n' + txt[m.end():]
    if lays:
        m = re.search(r'^data seg %d hex "[0-9a-f]*"\n' % U4_SEG, txt, re.M)
        txt = txt[:m.end()] + f'# seg {LUT_SEG}: number layout key ((I*32+F)*8+z+1) -> dense layout id (0 = none), see research/shapes\ndata seg {LUT_SEG} hex "{lut_bytes(lays).hex()}"\n# seg {ZM_SEG}: leading-zero class (stream zeros -> candidate-list class 0..3)\ndata seg {ZM_SEG} hex "000102030303030303"\n' + txt[m.end():]
        m = re.search(r'^proof 51 .*\n', txt, re.M)
        txt = txt[:m.end()] + 'proof 52 rule=func_region_effect func=11 slot=1 pre=owned post=owned\n' + f'br_table {BTID} default={K} targets=' + ','.join(str(i) for i in [K] + list(range(K))) + '\n' + txt[m.end():]
    txt = replace_func(txt, 11, build11s(opt, lays).text(), 'num_fast(pd, t | neg << 62) with layout-predicted specialization')
    if opt.get('utf8', 1):
        txt = replace_func(txt, 4, build4(opt).text(), 'utf8_run(p)')
    return txt, lays


if __name__ == '__main__':
    opt = dict(OPT)
    for a in sys.argv[2:]:
        k, v = a.split('=')
        opt[k] = int(v)
    open(sys.argv[1], 'w').write(make(opt)[0])
