#!/usr/bin/env python3
# Generator for the research/core cap::parse (func 12).  Dev tool: the deliverable is the emitted .rls.
# usage: gen_core.py OUT.rls [opt=val ...]   (assembles into a copy of src/cap.rls, replacing func 12)
import sys, re
from rb import *

ERR_SYNTAX, ERR_UTF8, ERR_MAX_DEPTH, ERR_UNCLOSED, ERR_NUMBER, ERR_STRING, ERR_EMPTY, ERR_PADDING, ERR_CAPACITY = 1, 2, 3, 4, 5, 6, 7, 8, 9
TAG_OBJ_START = 1 << 56
TAG_OBJ_END = 2 << 56
TAG_KEY = 5 << 56
TAG_STRING = 6 << 56
TAG_BOOL = 8 << 56
TAG_NULL = 9 << 56
KSH = 25                 # frame word: cnt (25 bits) | kind << 25 (3 bits) | open << 28
OSH = 28
CNTM = (1 << 25) - 1
ROOTFR = 7 << KSH
MAXLEN = 16777200
ESC_SEG = 3
BT_SEG = 5
U4_SEG = 4
BT_PROOF = 53

opt_cl2 = [1]
PRED = 1024
OPT = dict(rg=1, nl0=0, unroll=4, wsw=5, lim=900000, wsx=1, leaf11=0)
assert OPT['unroll'] >= 4


def build(opt, frag=False, fid=12, pre='p'):
    opt_cl2[0] = opt.get('cl2', 1)
    b = B(fid, pre)
    if frag:
        b.declare('len', 'stop', 'spos', 'pos', 't', 'dep', 'fr', 'c', 'lim', 'dlim')
    else:
        b.declare('len', 'pos', 't', 'dep', 'fr', 'c', 'lim')
    b.locs['sp'] = b.locs['wp'] = len(b.locs)
    b.locs['esc'] = b.locs['c']
    G, S = b.get, b.set

    def byte_at(p):
        wi = b.shr(p, 3)
        w = b.load(0, wi)
        sh = b.shl(b.band(p, 7), 3)
        return b.band(b.shr(w, sh), 255)

    def err(code):          # error at local pos
        p = G('pos')
        b.ret(b.neg(b.bor(b.shl(p, 8), code)))

    def err_at(p, code):
        b.ret(b.neg(b.bor(b.shl(p, 8), code)))

    def rd64(p):
        wi = b.shr(p, 3)
        w0 = b.load(0, wi)
        w1 = b.load(0, b.add(wi, 1))
        sh = b.shl(b.band(p, 7), 3)
        return b.bor(b.shr(w0, sh), b.shl(b.shl(w1, b.sub(63, sh)), 1))

    def hex4_ok(v):
        # bytes 2..5 of v are four hex digits -> mask; returns mask that is 0 iff all four are hex digits
        x = b.band(b.shr(v, 16), 0xffffffff)
        hi = b.band(x, 0x80808080)
        g30 = b.add(x, 0x50505050)
        g3a = b.add(x, 0x46464646)
        dig = b.band(g30, b.bxor(g3a, -1))
        y = b.bor(x, 0x20202020)
        g61 = b.add(y, 0x1f1f1f1f)
        g67 = b.add(y, 0x19191919)
        let = b.band(g61, b.bxor(g67, -1))
        ok = b.band(b.bor(dig, let), 0x80808080)
        return b.bor(hi, b.bxor(ok, 0x80808080))

    def esc_inline(pp):
        # pp: offset of a backslash (guarded by the caller).  Valid escapes (simple or \uXXXX) are consumed here;
        # anything else falls through to the generic SLOW path (which reports the error).
        v = rd64(pp)
        c1 = b.band(b.shr(v, 8), 255)
        kd = b.cast(b.emit('tab', 'ConstDataLoad', 'u8x1', a=ESC_SEG, b=c1))
        with b.if_(b.eq(kd, 1)):
            S('esc', 1)
            S('sp', b.add(pp, 2))
            b.br('SL')
        with b.if_(b.eq(kd, 2)):
            with b.if_(b.eq(hex4_ok(v), 0)):
                S('esc', 1)
                S('sp', b.add(pp, 6))
                if opt.get('burst', 1):
                    with b.if_(b.eq(b.shr(v, 48), 0x755c)):
                        b.br('BURSTB')
                b.br('SL')

    def nonspace(w):
        a = b.band(w, M)
        return b.band(b.bor(b.add(b.bxor(a, S20), M), w), H)

    def first_k(sp):        # byte index of the lowest flagged byte (flags at bit 7 of each byte)
        iso = b.band(sp, b.neg(sp))
        return iso, b.shr(b.mul(b.shr(iso, 7), IX), 56)

    # ---------------- whitespace.  c (local) < 33 on entry; pos/c locals updated ----------------
    def ws():
        c = G('c')
        p0 = G('pos')
        with b.block('WD'):
            if opt.get('sp1', 1):
                # a single space followed by a non-blank byte (": " style)
                with b.if_(b.mor(b.eq(c, 32), b.eq(c, 10)) if opt.get('nl0', 1) else b.eq(c, 32)):
                    p1 = b.add(p0, 1)
                    c1 = byte_at(p1)
                    with b.if_(b.gt(c1, 32)):
                        S('pos', p1)
                        S('c', c1)
                        b.br('WD')
            with b.block('W2'):
                with b.if_(b.eq(c, 10)):
                    S('wp', b.add(p0, 1))
                    b.else_()
                    with b.if_(b.eq(c, 32)):
                        S('wp', p0)
                        b.else_()
                        if opt.get('wsnl', 1):
                            with b.if_(b.mor(b.eq(c, 13), b.eq(c, 9))):
                                S('wp', b.add(p0, 1))
                                b.else_()
                                b.br('W2')
                        else:
                            b.br('W2')

                def seg(last):
                    # tier 1: spaces for up to wsw aligned words; a newline / CR / tab ends the run of spaces and (first
                    # segment only) restarts the space skipping behind it ("\n    " and ",\r\n    " style indentation)
                    p = G('wp')
                    wi = b.shr(p, 3)
                    w = b.load(0, wi)
                    sh8 = b.shl(b.band(p, 7), 3)
                    keep = b.shl(-1, sh8)
                    if opt.get('nl1', 1):
                        b0 = b.band(b.shr(b.bxor(w, S20), sh8), 255)
                        with b.if_(b.mnot(b.eq(b0, 0))):
                            cc0 = b.bxor(b0, 32)
                            with b.if_(b.gt(cc0, 32)):
                                S('pos', p)
                                S('c', cc0)
                                b.br('WD')
                    for i in range(opt['wsw']):
                        if i:
                            wi = b.add(wi, 1)
                            w = b.load(0, wi)
                        if opt.get('wsx', 1):
                            xx = b.bxor(w, S20)
                            if not i:
                                xx = b.band(xx, keep)
                            cond = b.mnot(b.eq(xx, 0))
                        else:
                            ns = nonspace(w) if i else b.band(nonspace(w), keep)
                            cond = b.mnot(b.eq(ns, 0))
                        with b.if_(cond):
                            if opt.get('wsx', 1):
                                ns = b.band(b.bor(b.add(b.band(xx, M), M), xx), H)
                            iso, k = first_k(ns)
                            pp = b.add(b.shl(wi, 3), k)
                            cc = b.band(b.shr(w, b.shl(k, 3)), 255)
                            with b.if_(b.gt(cc, 32)):
                                S('pos', pp)
                                S('c', cc)
                                b.br('WD')
                            if not last:
                                with b.if_(b.mor(b.eq(cc, 10), b.mor(b.eq(cc, 13), b.eq(cc, 9)))):
                                    S('wp', b.add(pp, 1))
                                    b.br('W3')
                            b.br('W2')
                    b.br('W2')

                if opt.get('wsnl', 1):
                    with b.block('W3'):
                        seg(False)
                    seg(True)
                else:
                    seg(True)
                # fell off the unrolled words: tier 2
            # tier 2 (generic exact skipper)
            np_ = b.add(G('pos'), 1) if opt.get('leaf') else b.call(9, G('pos'))
            S('pos', np_)
            S('c', byte_at(np_))

    # ---------------- string scan: starts after quote at local pos; sp = closing quote offset, esc ----------------
    def classify(w):
        a = b.band(w, M)
        p = b.add(b.bxor(a, Q22), M)
        u = b.add(b.bxor(a, B5C), M)
        p = b.band(p, u)
        p = b.band(p, b.add(a, C60))
        if opt_cl2[0]:
            return b.band(b.bor(b.bxor(p, -1), w), H)
        z = b.band(p, b.bxor(w, -1))
        return b.band(b.bxor(z, -1), H)

    GUARD = 900000

    def scan_ls():
        S('sp', b.add(G('pos'), 1))
        S('esc', 0)
        with b.block('SD'):
            with b.loop('SL'):
                r = b.call(10, G('sp'), b.bor(b.shl(G('pos'), 1), G('esc')))
                S('sp', b.band(r, 0xffffffff))
                S('esc', b.band(b.shr(r, 32), 1))
                b.brif(b.eq(b.shr(r, 33), 0), 'SD')
                pp = G('sp')
                with b.if_(b.mnot(b.lt(b.sub(pp, G('pos')), GUARD))):
                    r = b.call(6, pp)
                    with b.if_(b.lt(r, 0)):
                        isu = b.cast(b.eq(r, -2))
                        code = b.sub(ERR_STRING, b.shl(isu, 2))
                        err(code)
                    S('esc', b.bor(G('esc'), b.shr(r, 62)))
                    S('sp', b.band(r, (1 << 62) - 1))
                    b.br('SD')
                cb = byte_at(G('sp'))
                with b.if_(b.lt(cb, 32)):
                    err(ERR_STRING)
                with b.if_(b.eq(cb, 92)):
                    npos = b.call(5, G('sp'))
                    with b.if_(b.lt(npos, 0)):
                        err(ERR_STRING)
                    S('esc', 1)
                    S('sp', npos)
                    b.br('SL')
                npos = b.call(4, G('sp'))
                with b.if_(b.lt(npos, 0)):
                    err(ERR_UTF8)
                S('sp', npos)
                b.br('SL')

    def scan():
        if opt.get('ls', 0):
            return scan_ls()
        S('sp', b.add(G('pos'), 1))
        S('esc', 0)
        with b.block('SD'):
            with b.loop('SL'):
              with b.block('BURSTB'):
                with b.block('SLOW'):
                    wb = b.shr(G('sp'), 3)
                    for i in range(opt['unroll']):
                        wi = b.add(wb, i) if i else wb
                        w = b.load(0, wi)
                        spf = classify(w)
                        if i == 0:
                            keep = b.shl(-1, b.shl(b.band(G('sp'), 7), 3))
                            spf = b.band(spf, keep)
                        with b.if_(b.mnot(b.eq(spf, 0))):
                            iso, k = first_k(spf)
                            pp = b.add(b.shl(wi, 3), k) if opt.get('wic', 1) else b.add(b.shl(b.add(b.shr(G('sp'), 3), i) if i else b.shr(G('sp'), 3), 3), k)
                            S('sp', pp)
                            cb = b.band(b.shr(w, b.shl(k, 3)), 255)
                            with b.if_(b.eq(cb, 34)):
                                b.br('SD')
                            if opt.get('esc', 1):
                                with b.if_(b.eq(cb, 92)):
                                    with b.if_(b.lt(b.sub(pp, G('pos')), GUARD)):
                                        esc_inline(pp)
                            b.br('SLOW')
                    S('sp', b.shl(b.add(b.shr(G('sp'), 3), opt['unroll']), 3))
                    b.br('SL')
                # ---- slow path: sp = offset of a backslash / control / non-ASCII byte ----
                pp = G('sp')
                with b.if_(b.mnot(b.lt(b.sub(pp, G('pos')), GUARD))):
                    # very long string: hand the remainder to the budgeted scan_string (func 6)
                    r = b.add(pp, 0) if opt.get('leaf') else b.call(6, pp)
                    with b.if_(b.lt(r, 0)):
                        isu = b.cast(b.eq(r, -2))
                        code = b.sub(ERR_STRING, b.shl(isu, 2))
                        err(code)
                    S('esc', b.bor(G('esc'), b.shr(r, 62)))
                    S('sp', b.band(r, (1 << 62) - 1))
                    b.br('SD')
                cb = byte_at(G('sp'))
                with b.if_(b.lt(cb, 32)):
                    err(ERR_STRING)
                with b.if_(b.eq(cb, 92)):
                    npos = b.add(G('sp'), 2) if opt.get('leaf') else b.call(5, G('sp'))
                    with b.if_(b.lt(npos, 0)):
                        err(ERR_STRING)
                    S('esc', 1)
                    S('sp', npos)
                    b.br('SL')
                npos = b.add(G('sp'), 2) if opt.get('leaf') else b.call(4, G('sp'))
                with b.if_(b.lt(npos, 0)):
                    err(ERR_UTF8)
                S('sp', npos)
                b.br('SL')
              if opt.get('burst', 1):
                # consecutive \\uXXXX escapes (sp = offset of the next backslash, esc already set)
                with b.loop('EL'):
                    pp = G('sp')
                    with b.if_(b.mnot(b.lt(b.sub(pp, G('pos')), GUARD))):
                        b.br('SL')
                    v = rd64(pp)
                    with b.if_(b.mnot(b.eq(hex4_ok(v), 0))):
                        b.br('SL')
                    S('sp', b.add(pp, 6))
                    with b.if_(b.eq(b.shr(v, 48), 0x755c)):
                        b.br('EL')
                    b.br('SL')

    def rec(tag, tvar_hdr, payload):
        t = G('t')
        t2 = b.shl(t, 1)
        b.store(2, t2, tvar_hdr)
        b.store(2, b.add(t2, 1), payload)
        S('t', b.add(t, 1))

    # ---------------- object key + colon; entry: locals pos, c valid (c may be ws when do_ws) ----------------
    def key(do_ws):
        if do_ws:
            with b.if_(b.ltu(G('c'), 33)):
                ws()
        c = G('c')
        with b.if_(b.mnot(b.eq(c, 34))):
            err(ERR_SYNTAX)
        scan()
        pos = G('pos')
        e = G('sp')
        es = G('esc')
        ps = b.add(pos, 1)
        hdr = b.bor(b.bor(TAG_KEY, b.shl(es, 48)), ps)
        rec(TAG_KEY, hdr, b.sub(e, ps))
        q = b.add(e, 1)
        K2 = opt.get('k2', 1)
        with b.block('KD'):
            if K2:
                v2 = rd64(q)
                cq = b.band(v2, 255)
                with b.if_(b.eq(cq, 58)):
                    S('pos', b.add(q, 1))
                    S('c', b.band(b.shr(v2, 8), 255))
                    b.br('KD')
            else:
                cq = byte_at(q)
                with b.if_(b.eq(cq, 58)):
                    S('pos', b.add(q, 1))
                    S('c', byte_at(b.add(q, 1)))
                    b.br('KD')
            S('pos', q)
            S('c', cq)
            with b.if_(b.ltu(cq, 33)):
                ws()
            p2 = G('pos')
            with b.if_(b.mnot(b.eq(G('c'), 58))):
                err_at(p2, ERR_SYNTAX)
            S('pos', b.add(p2, 1))
            S('c', byte_at(G('pos')))


    X30 = 0x3030303030303030
    X76 = 0x7676767676767676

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

    def nondigit(x):      # flags (bit 7 of each byte) of bytes of x = v ^ 0x30.. that are not digits
        return b.band(b.bor(b.add(b.band(x, M), X76), x), H)

    def int_inline(neg, pos, pd, t):
        # short integers handled without a call; anything else falls through to the generic call
        with b.block('NS'):
            v = rd64(pd)
            x = b.bxor(v, X30)
            nd = nondigit(x)
            hdr = b.bor(7 << 56, pos)
            def fin(val, newpos):
                pay = b.neg(val) if neg else val
                b.store(2, b.shl(t, 1), hdr)
                b.store(2, b.add(b.shl(t, 1), 1), pay)
                S('t', b.add(t, 1))
                S('pos', newpos)
                b.br('VD')
            with b.if_(b.mnot(b.eq(nd, 0))):
                iso, k = first_k(nd)
                b.brif(b.eq(k, 0), 'NS')
                term = b.band(b.shr(v, b.shl(k, 3)), 255)
                b.brif(b.eq(term, 46), 'NS')
                b.brif(b.eq(b.bor(term, 32), 101), 'NS')
                with b.if_(b.eq(b.band(v, 255), 48)):
                    b.brif(b.mnot(b.eq(k, 1)), 'NS')
                    if neg:
                        b.br('NS')
                y = b.shl(x, b.shl(b.sub(8, k), 3))
                fin(cascade(y), b.add(pd, k))
            if opt['ints'] >= 2:
                pd2 = b.add(pd, 8)
                v2 = rd64(pd2)
                x2 = b.bxor(v2, X30)
                nd2 = nondigit(x2)
                b.brif(b.eq(nd2, 0), 'NS')
                b.brif(b.eq(b.band(v, 255), 48), 'NS')
                iso2, k2 = first_k(nd2)
                term = b.band(b.shr(v2, b.shl(k2, 3)), 255)
                b.brif(b.eq(term, 46), 'NS')
                b.brif(b.eq(b.bor(term, 32), 101), 'NS')
                y2 = b.shl(b.shl(x2, b.shl(b.sub(7, k2), 3)), 8)
                pw = b.emit('pw', 'ConstDataLoad', 'i64x1', a=1, b=b.shl(k2, 3))
                val = b.add(b.mul(cascade(x), pw), cascade(y2))
                fin(val, b.add(pd2, k2))

    # ---------------- value ----------------
    def number(neg):
        pos = G('pos')
        t = G('t')
        pd = b.add(pos, 1) if neg else pos
        ta = b.bor(t, 1 << 62) if neg else t
        if opt.get('ints'):
            int_inline(neg, pos, pd, t)
        if opt.get('leaf'):
            S('wp', pd)
            with b.block('NB'):
                with b.loop('NL'):
                    cn = byte_at(G('wp'))
                    ok = b.mor(b.ltu(b.sub(cn, 43), 15), b.mor(b.eq(cn, 101), b.eq(cn, 69)))
                    b.brif(b.mnot(ok), 'NB')
                    S('wp', b.add(G('wp'), 1))
                    b.br('NL')
            r = G('wp')
        else:
            r = b.call(11, pd, ta)
        if opt.get('leaf11', 1):
            with b.if_(b.eq(r, -2)):
                # not handled by the fast path: the generic parser (func 8) writes the record
                r2 = b.call(8, b.sub(pd, 1) if neg else pd, t)
                with b.if_(b.lt(r2, 0)):
                    err(ERR_NUMBER)
                S('t', b.add(t, 1))
                S('pos', r2)
                if opt.get('cn', 1):
                    S('c', byte_at(r2))
                b.br('VD')
        with b.if_(b.lt(r, 0)):
            err(ERR_NUMBER)
        S('t', b.add(t, 1))
        if opt.get('cn', 1):
            S('pos', b.band(r, 0xffffffff))
            S('c', b.shr(r, 32))
        else:
            S('pos', r)
        b.br('VD')

    def open_(kind):
        dep = G('dep')
        with b.if_(b.mnot(b.lt(dep, G('dlim') if frag else 1024))):
            err(ERR_MAX_DEPTH)
        b.store(1, dep, G('fr'))
        S('dep', b.add(dep, 1))
        t = G('t')
        S('fr', b.bor(b.shl(t, OSH), kind << KSH))
        S('t', b.add(t, 1))
        p1 = b.add(G('pos'), 1)
        S('pos', p1)
        c = byte_at(p1)
        S('c', c)
        with b.if_(b.ltu(c, 33)):
            ws()
        c = G('c')
        with b.if_(b.eq(c, 93 if kind else 125)):
            b.br('VD')
        S('fr', b.add(G('fr'), 1))
        if not kind:
            key(False)
        b.br('VL')

    # ---------------- main ----------------
    V0INIT = 6 << KSH
    HDR = 1100

    def finish(retpos):
        b.store(1, HDR, G('t'))
        b.store(1, HDR + 1, G('dep'))
        b.store(1, HDR + 2, G('fr'))
        b.ret(retpos)

    def handler_u():
        # comma in a virtual frame of still unknown kind (kind field 6): the next element decides (string + ':' = object)
        S('fr', b.add(G('fr'), 1))
        p1 = b.add(G('pos'), 1)
        S('pos', p1)
        S('c', byte_at(p1))
        with b.if_(b.ltu(G('c'), 33)):
            ws()
        with b.if_(b.eq(G('c'), 34)):
            scan()
            es = G('esc')
            pos_s = G('pos')
            e = G('sp')
            ps = b.add(pos_s, 1)
            q = b.add(e, 1)
            cq = byte_at(q)
            S('pos', q)
            S('c', cq)
            with b.if_(b.ltu(cq, 33)):
                ws()
            with b.if_(b.eq(G('c'), 58)):
                rec(TAG_KEY, b.bor(b.bor(TAG_KEY, b.shl(es, 48)), ps), b.sub(e, ps))
                np_ = b.add(G('pos'), 1)
                S('pos', np_)
                S('c', byte_at(np_))
                S('fr', b.bxor(G('fr'), 6 << KSH))
                b.br('VL')
            rec(TAG_STRING, b.bor(b.bor(TAG_STRING, b.shl(es, 48)), ps), b.sub(e, ps))
            S('pos', q)
            S('c', cq)
            S('fr', b.bxor(G('fr'), 7 << KSH))
            b.br('AL')
        S('fr', b.bxor(G('fr'), 7 << KSH))
        b.br('VL')

    if frag:
        sp0 = G('spos')
        with b.if_(b.eq(sp0, 0)):
            S('pos', 0)
            S('t', 0)
            S('dep', 0)
            S('fr', ROOTFR)
            S('dlim', 1024)
            b.else_()
            S('pos', sp0)
            S('t', 1024)
            S('dep', 1024)
            S('fr', V0INIT)
            S('dlim', 1088)
        if opt.get('_K') is not None:
            b.store(1, PRED, opt['_K'])
            b.store(1, PRED + 1, 0)
            b.store(1, PRED + 2, 0)
        S('c', byte_at(G('pos')))
    else:
        # --- argument / arena checks (as the original) ---
        ln = G('len')
        with b.if_(b.lt(ln, 1)):
            b.ret(-ERR_EMPTY)
        with b.if_(b.gt(ln, MAXLEN)):
            b.ret(-ERR_CAPACITY)
        srcw = b.rlen(0)
        need = b.add(b.shr(ln, 3), 2)
        with b.if_(b.lt(srcw, need)):
            b.ret(-ERR_PADDING)
        tailw = b.load(0, b.shr(ln, 3))
        tail = b.shr(tailw, b.shl(b.band(ln, 7), 3))
        with b.if_(b.mnot(b.eq(tail, 0))):
            b.ret(-ERR_PADDING)
        stklow = b.lt(b.rlen(1), 2048)
        tapelow = b.lt(b.rlen(2), b.shl(ln, 1))
        with b.if_(b.mor(stklow, tapelow)):
            b.ret(-ERR_CAPACITY)
        S('pos', 0)
        S('t', 0)
        S('dep', 0)
        S('fr', ROOTFR)
        if opt.get('_K') is not None:
            b.store(1, PRED, opt['_K'])           # number-layout predictor state (research/shapes): candidate list | score << 24
            b.store(1, PRED + 1, 0)                   # parked list
            b.store(1, PRED + 2, 0)                   # attempt hold counter
        S('c', b.band(b.load(0, 0), 255))

    with b.block('OB'):
        with b.loop('OL', proof=50):
            S('lim', b.add(G('pos'), opt['lim']))
            with b.block('VB'):
                with b.loop('VL', proof=51):
                    pos = G('pos')
                    b.brif(b.mnot(b.lt(pos, G('lim'))), 'VB')
                    # ===== VALUE =====
                    with b.if_(b.ltu(G('c'), 33)):
                        ws()
                    c = G('c')
                    pos = G('pos')
                    RG = opt.get('rg', 0)
                    cg_ = (lambda: G('c')) if RG else (lambda: c)
                    pg_ = (lambda: G('pos')) if RG else (lambda: pos)
                    with b.block('VD'):
                        def case_string():
                            scan()
                            pos_s = G('pos')
                            e = G('sp')
                            ps = b.add(pos_s, 1)
                            hdr = b.bor(b.bor(TAG_STRING, b.shl(G('esc'), 48)), ps)
                            rec(TAG_STRING, hdr, b.sub(e, ps))
                            q = b.add(e, 1)
                            S('pos', q)
                            if opt.get('cn', 1):
                                S('c', byte_at(q))
                            b.br('VD')
                        if opt.get('bt', 0):
                            sel = b.emit('cls', 'ConstDataLoad', 'u8x1', proof=BT_PROOF, a=BT_SEG, b=b.band(c, 255))
                            with b.block('BD'):
                                with b.block('B4'):
                                    with b.block('B3'):
                                        with b.block('B2'):
                                            with b.block('B1'):
                                                with b.block('B0'):
                                                    b.emit('bt', 'BrTable', 'i64x1', a=sel, b=0)
                                                case_string()
                                            number(0)
                                        number(1)
                                    open_(0)
                                open_(1)
                        elif opt.get('numfirst', 0):
                            with b.if_(b.ltu(b.sub(c, 48), 10)):
                                number(0)
                            with b.if_(b.eq(c, 45)):
                                number(1)
                            with b.if_(b.eq(c, 34)):
                                case_string()
                            with b.if_(b.eq(c, 123)):
                                open_(0)
                            with b.if_(b.eq(c, 91)):
                                open_(1)
                        else:
                            with b.if_(b.eq(cg_(), 34)):
                                case_string()
                            with b.if_(b.ltu(b.sub(cg_(), 48), 10)):
                                number(0)
                            with b.if_(b.eq(cg_(), 45)):
                                number(1)
                            with b.if_(b.eq(cg_(), 123)):
                                open_(0)
                            with b.if_(b.eq(cg_(), 91)):
                                open_(1)
                        pos = pg_()
                        c = cg_()
                        # true / false / null
                        wi = b.shr(pos, 3)
                        w0 = b.load(0, wi)
                        w1 = b.load(0, b.add(wi, 1))
                        sh = b.shl(b.band(pos, 7), 3)
                        lit = b.bor(b.shr(w0, sh), b.shl(b.shl(w1, b.sub(63, sh)), 1))
                        lit4 = b.band(lit, 0xffffffff)
                        lit5 = b.band(lit, 0xffffffffff)
                        istrue = b.eq(lit4, 1702195828)
                        isfalse = b.eq(lit5, 435728179558)
                        isnull = b.eq(lit4, 1819047278)
                        istf = b.mor(istrue, isfalse)
                        with b.if_(istf):
                            bv = b.cast(istrue)
                            rec(TAG_BOOL, b.bor(TAG_BOOL, bv), 0)
                            np2 = b.add(pos, b.sub(5, bv))
                            S('pos', np2)
                            if opt.get('cn', 1):
                                S('c', byte_at(np2))
                            b.br('VD')
                        with b.if_(isnull):
                            rec(TAG_NULL, TAG_NULL, 0)
                            np2 = b.add(pos, 4)
                            S('pos', np2)
                            if opt.get('cn', 1):
                                S('c', byte_at(np2))
                            b.br('VD')
                        if frag:
                            # fragment entry: the first token is the boundary comma in the virtual frame -> AFTER state
                            with b.if_(b.mand(b.eq(c, 44), b.eq(G('fr'), V0INIT))):
                                b.br('VD')
                        # anything else: syntax / unclosed / empty
                        veof = b.mand(b.eq(c, 0), b.mnot(b.lt(pos, G('len'))))
                        vc = b.cast(veof)
                        vroot = b.cast(b.mand(veof, b.eq(G('dep'), 0)))
                        code = b.add(ERR_SYNTAX, b.add(b.mul(vc, 3), b.mul(vroot, 3)))
                        err_at(pos, code)
                    # ===== AFTER a value =====
                    with b.block('AB'):
                        with b.loop('AL', proof=51):
                            pos = G('pos')
                            c = G('c') if opt.get('cn', 1) else byte_at(pos)
                            if not opt.get('cn', 1):
                                S('c', c)
                            with b.if_(b.ltu(c, 33)):
                                ws()
                            c = G('c')
                            pos = G('pos')
                            fr = G('fr')
                            with b.if_(b.eq(c, 44)):
                                if frag:
                                    with b.if_(b.mnot(b.lt(pos, G('stop')))):
                                        finish(pos)
                                with b.if_(b.eq(b.band(fr, 6 << KSH), 0)):
                                    fr1 = b.add(fr, 1)
                                    S('fr', fr1)
                                    p1 = b.add(pos, 1)
                                    S('pos', p1)
                                    S('c', byte_at(p1))
                                    with b.if_(b.eq(b.band(fr1, 1 << KSH), 0)):
                                        key(True)
                                    b.br('VL')
                                if frag:
                                    with b.if_(b.eq(b.band(fr, 7 << KSH), 6 << KSH)):
                                        handler_u()
                            if opt.get('rg', 0):
                                c = G('c'); fr = G('fr'); pos = G('pos')
                            ek = b.add(c, b.band(b.shr(fr, 20), 0xe0))
                            with b.if_(b.eq(ek, 125)):
                                t = G('t')
                                kb = b.band(fr, 1 << KSH)
                                ks = b.shl(kb, 32)
                                op_ = b.shr(fr, OSH)
                                cnt = b.band(fr, CNTM)
                                t2 = b.shl(t, 1)
                                b.store(2, t2, b.bor(b.add(TAG_OBJ_END, ks), op_))
                                b.store(2, b.add(t2, 1), 0)
                                o2 = b.shl(op_, 1)
                                b.store(2, o2, b.bor(b.add(TAG_OBJ_START, ks), t))
                                b.store(2, b.add(o2, 1), cnt)
                                S('t', b.add(t, 1))
                                np2 = b.add(pos, 1)
                                S('pos', np2)
                                if opt.get('cn', 1):
                                    S('c', byte_at(np2))
                                d1 = b.sub(G('dep'), 1)
                                S('dep', d1)
                                S('fr', b.load(1, d1))
                                b.br('AL')
                            if opt.get('rg', 0):
                                c = G('c'); pos = G('pos')
                            if frag:
                                with b.if_(b.mand(b.eq(b.band(fr, 7 << KSH), 6 << KSH), b.mor(b.eq(c, 93), b.eq(c, 125)))):
                                    S('fr', b.bxor(fr, b.shl(b.add(6, b.cast(b.eq(c, 93))), KSH)))
                                    b.br('AL')
                            with b.if_(b.eq(c, 0)):
                                with b.if_(b.mnot(b.lt(pos, G('len')))):
                                    if frag:
                                        finish(pos)
                                    with b.if_(b.eq(G('dep'), 0)):
                                        b.ret(b.shl(G('t'), 1))
                                    err_at(pos, ERR_UNCLOSED)
                            if opt.get('edef', 1):
                                # an exponent right after a number: the fast number path stops before 'e'/'E'; re-parse the
                                # previous NUMBER record with the generic parser (func 8) and continue after it
                                with b.if_(b.mand(b.eq(b.bor(c, 32), 101), b.lt(0, G('t')))):
                                    tp = b.sub(G('t'), 1)
                                    ph = b.load(2, b.shl(tp, 1))
                                    with b.if_(b.eq(b.shr(ph, 56), 7)):
                                        p0 = b.band(ph, (1 << 48) - 1)
                                        r = b.call(8, p0, tp)
                                        with b.if_(b.lt(r, 0)):
                                            err_at(p0, ERR_NUMBER)
                                        with b.if_(b.lt(pos, r)):
                                            S('pos', r)
                                            if opt.get('cn', 1):
                                                S('c', byte_at(r))
                                            b.br('AL')
                            err_at(pos, ERR_SYNTAX)
                    b.br('VL')
            b.br('OL')
    b.finish(-ERR_CAPACITY)
    return b


def build4(opt):
    """func 4: utf8_run(p) -> offset of the first ASCII byte at/after p ([p, result) = well-formed multi-byte
    sequences) or -1.  Fast steps: 2 x 3-byte sequences (CJK etc.), 4 x 2-byte sequences, leading valid 2-byte
    pairs of a window (partial), 4-byte sequences via a lead/second-byte table, else one sequence."""
    b = B(4, 'u')
    b.declare('p', 'bud')
    G, S = b.get, b.set
    with b.block('OB'):
        with b.loop('OL', proof=50):
            S('bud', 0)
            with b.block('IB'):
                with b.loop('IL', proof=51):
                    bud = G('bud')
                    b.brif(b.mnot(b.lt(bud, 999999)), 'IB')
                    S('bud', b.add(bud, 1))
                    p = G('p')
                    wi = b.shr(p, 3)
                    w0 = b.load(0, wi)
                    w1 = b.load(0, b.add(wi, 1))
                    sh = b.shl(b.band(p, 7), 3)
                    v = b.bor(b.shr(w0, sh), b.shl(b.shl(w1, b.sub(63, sh)), 1))
                    if opt.get('ubr', 0):
                        c0 = b.band(v, 255)
                        with b.if_(b.ltu(c0, 128)):
                            b.ret(G('p'))
                        if opt.get('u3', 1):
                            with b.if_(b.mnot(b.ltu(c0, 224))):
                                with b.if_(b.eq(b.band(v, 0x0000C0C0F0C0C0F0), 0x00008080E08080E0)):
                                    u = b.band(v, 0x0F00000F)
                                    s1 = b.add(u, 0x0F00000F)
                                    s2 = b.add(b.bxor(u, 0x0D00000D), 0x0F00000F)
                                    fin = b.band(b.band(s1, s2), 0x10000010)
                                    with b.if_(b.eq(fin, 0x10000010)):
                                        S('p', b.add(G('p'), 6))
                                        b.br('IL')

                    else:
                        if opt.get('u3', 1):
                            with b.if_(b.eq(b.band(v, 0x0000C0C0F0C0C0F0), 0x00008080E08080E0)):
                                u = b.band(v, 0x0F00000F)
                                s1 = b.add(u, 0x0F00000F)
                                s2 = b.add(b.bxor(u, 0x0D00000D), 0x0F00000F)
                                fin = b.band(b.band(s1, s2), 0x10000010)
                                with b.if_(b.eq(fin, 0x10000010)):
                                    S('p', b.add(G('p'), 6))
                                    b.br('IL')
                        c0 = b.band(v, 255)
                        with b.if_(b.ltu(c0, 128)):
                            b.ret(G('p'))
                    fm = b.band(v, -4548423552103038752)
                    fc1 = b.eq(fm, -9169187277044154176)
                    fl = b.band(v, 8444378152304670)
                    flh = b.band(b.add(fl, 9223231297218904063), -9223231297218904064)
                    fc2 = b.eq(flh, -9223231297218904064)
                    with b.if_(b.mand(fc1, fc2)):
                        S('p', b.add(G('p'), 8))
                        b.br('IL')
                    if opt.get('u2p', 1):
                        # leading valid 2-byte pairs of the window (0..3 here; all four was handled above)
                        vl = b.band(v, 0x00FF00FF00FF00FF)
                        vc = b.band(b.shr(v, 8), 0x00FF00FF00FF00FF)
                        la = b.add(vl, 0x7F3E7F3E7F3E7F3E)      # bit15: lead >= 0xC2
                        lb = b.add(vl, 0x7F207F207F207F20)      # bit15: lead >= 0xE0
                        ca = b.add(vc, 0x7F807F807F807F80)      # bit15: cont >= 0x80
                        cb_ = b.add(vc, 0x7F407F407F407F40)     # bit15: cont >= 0xC0
                        okm = b.band(b.band(la, b.bxor(lb, -1)), b.band(ca, b.bxor(cb_, -1)))
                        bad = b.bxor(b.band(okm, 0x8000800080008000), 0x8000800080008000)
                        with b.if_(b.mnot(b.eq(bad, 0))):
                            iso = b.band(bad, b.neg(bad))
                            n = b.shr(b.mul(b.shr(iso, 15), 0x0000000100020003), 48)
                            with b.if_(b.mnot(b.eq(n, 0))):
                                S('p', b.add(G('p'), b.shl(n, 1)))
                                b.br('IL')
                    b1 = b.band(b.shr(v, 8), 255)
                    b2 = b.band(b.shr(v, 16), 255)
                    b3 = b.band(b.shr(v, 24), 255)
                    ct1 = b.eq(b.band(b1, 192), 128)
                    ct2 = b.eq(b.band(b2, 192), 128)
                    ct3 = b.eq(b.band(b3, 192), 128)
                    with b.if_(b.ltu(c0, 194)):
                        b.ret(-1)
                    with b.if_(b.ltu(c0, 224)):
                        with b.if_(b.mnot(ct1)):
                            b.ret(-1)
                        S('p', b.add(G('p'), 2))
                        b.br('IL')
                    with b.if_(b.ltu(c0, 240)):
                        lo = b.add(128, b.shl(b.cast(b.eq(c0, 224)), 5))
                        hi = b.sub(191, b.shl(b.cast(b.eq(c0, 237)), 5))
                        rbad = b.mor(b.ltu(b1, lo), b.ltu(hi, b1))
                        with b.if_(b.mor(rbad, b.mnot(ct2))):
                            b.ret(-1)
                        S('p', b.add(G('p'), 3))
                        b.br('IL')
                    if opt.get('u4', 1):
                        with b.if_(b.eq(b.band(v, 0xC0C0C0F8), 0x808080F0)):
                            idx = b.add(b.shl(b.sub(c0, 240), 2), b.band(b.shr(b1, 4), 3))
                            ok = b.emit('t4', 'ConstDataLoad', 'u8x1', a=U4_SEG, b=idx)
                            with b.if_(b.eq(b.cast(ok), 1)):
                                S('p', b.add(G('p'), 4))
                                b.br('IL')
                        b.ret(-1)
                    with b.if_(b.ltu(c0, 245)):
                        lo = b.add(128, b.shl(b.cast(b.eq(c0, 240)), 4))
                        hi = b.sub(191, b.mul(b.cast(b.eq(c0, 244)), 48))
                        rbad = b.mor(b.ltu(b1, lo), b.ltu(hi, b1))
                        with b.if_(b.mor(rbad, b.mnot(b.mand(ct2, ct3)))):
                            b.ret(-1)
                        S('p', b.add(G('p'), 4))
                        b.br('IL')
                    b.ret(-1)
            b.br('OL')
    b.finish(-1)
    return b



def build10(opt):
    """func 10 (replaces the unused key_colon): scan_leaf(sp, pos<<1 | esc) -> sp' | esc << 32 | slow << 33.
    Leaf (no Call): scans ASCII text, handling valid escapes inline, until the closing quote (slow=0) or a byte that
    needs the generic path (slow=1: control / non-ASCII / bad escape / guard)."""
    b = B(10, 'l')
    b.declare('sp', 'st')
    b.locs['esc'] = len(b.locs)
    b.declare('pos')
    G, S = b.get, b.set
    M_, H_ = M, H
    def byte_ok_class(w):
        a = b.band(w, M)
        p = b.add(b.bxor(a, Q22), M)
        u = b.add(b.bxor(a, B5C), M)
        p = b.band(p, u)
        p = b.band(p, b.add(a, C60))
        return b.band(b.bor(b.bxor(p, -1), w), H)
    def rd64(p):
        wi = b.shr(p, 3)
        w0 = b.load(0, wi)
        w1 = b.load(0, b.add(wi, 1))
        sh = b.shl(b.band(p, 7), 3)
        return b.bor(b.shr(w0, sh), b.shl(b.shl(w1, b.sub(63, sh)), 1))
    def hex4_ok(v):
        x = b.band(b.shr(v, 16), 0xffffffff)
        hi = b.band(x, 0x80808080)
        g30 = b.add(x, 0x50505050)
        g3a = b.add(x, 0x46464646)
        dig = b.band(g30, b.bxor(g3a, -1))
        y = b.bor(x, 0x20202020)
        g61 = b.add(y, 0x1f1f1f1f)
        g67 = b.add(y, 0x19191919)
        let = b.band(g61, b.bxor(g67, -1))
        ok = b.band(b.bor(dig, let), 0x80808080)
        return b.bor(hi, b.bxor(ok, 0x80808080))
    def ret(slow):
        b.ret(b.bor(b.bor(G('sp'), b.shl(G('esc'), 32)), slow << 33))
    S('esc', b.band(G('st'), 1))
    S('pos', b.shr(G('st'), 1))
    with b.loop('SL'):
        with b.block('BURSTB'):
            with b.block('SLOW'):
                wb = b.shr(G('sp'), 3)
                for i in range(opt['unroll']):
                    wi = b.add(wb, i) if i else wb
                    w = b.load(0, wi)
                    spf = byte_ok_class(w)
                    if i == 0:
                        spf = b.band(spf, b.shl(-1, b.shl(b.band(G('sp'), 7), 3)))
                    with b.if_(b.mnot(b.eq(spf, 0))):
                        iso = b.band(spf, b.neg(spf))
                        k = b.shr(b.mul(b.shr(iso, 7), IX), 56)
                        pp = b.add(b.shl(wi, 3), k)
                        S('sp', pp)
                        cb = b.band(b.shr(w, b.shl(k, 3)), 255)
                        with b.if_(b.eq(cb, 34)):
                            ret(0)
                        with b.if_(b.eq(cb, 92)):
                            with b.if_(b.lt(b.sub(pp, G('pos')), 900000)):
                                v = rd64(pp)
                                c1 = b.band(b.shr(v, 8), 255)
                                kd = b.cast(b.emit('tab', 'ConstDataLoad', 'u8x1', a=ESC_SEG, b=c1))
                                with b.if_(b.eq(kd, 1)):
                                    S('esc', 1)
                                    S('sp', b.add(pp, 2))
                                    b.br('SL')
                                with b.if_(b.eq(kd, 2)):
                                    with b.if_(b.eq(hex4_ok(v), 0)):
                                        S('esc', 1)
                                        S('sp', b.add(pp, 6))
                                        with b.if_(b.eq(b.shr(v, 48), 0x755c)):
                                            b.br('BURSTB')
                                        b.br('SL')
                        b.br('SLOW')
                S('sp', b.shl(b.add(b.shr(G('sp'), 3), opt['unroll']), 3))
                b.br('SL')
            ret(1)
        with b.loop('EL'):
            pp = G('sp')
            with b.if_(b.mnot(b.lt(b.sub(pp, G('pos')), 900000))):
                b.br('SL')
            v = rd64(pp)
            with b.if_(b.mnot(b.eq(hex4_ok(v), 0))):
                b.br('SL')
            S('sp', b.add(pp, 6))
            with b.if_(b.eq(b.shr(v, 48), 0x755c)):
                b.br('EL')
            b.br('SL')
    b.finish(0)
    return b



def build11(opt):
    """func 11: num_fast(pd, t | neg << 62) -> offset after the number (record t written) or -1.
    Loop-free scanner: the 8-digit windows share one alignment shift and the decimal point is removed from the digit
    stream by a byte merge, so a number needs at most three SWAR digit cascades.  Whatever it does not accept (exponent,
    leading zeros, > 7 integer digits in a decimal, > 15 integer digits, > 19 digits, errors, decimals within 3 words of
    the end of the buffer) goes to parse_number (func 8) exactly like the old function."""
    b = B(11, 'n')
    b.declare('pd', 'targ', 'nzl')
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

    def store_int(val, endpos, tc):
        if LATE:
            ng, hdr_, t2_ = derive()
        else:
            ng, hdr_, t2_ = neg, hdr, t2
        nm = b.sub(0, ng)
        pay = b.sub(b.bxor(val, nm), nm)
        b.store(2, t2_, hdr_)
        b.store(2, b.add(t2_, 1), pay)
        b.ret(packed(endpos, tc))

    def conv(wv, ntot, fc, pe, tc):
        """decimal w * 10^-fc (ntot digits incl. leading zeros): writes the f64 record, returns pe"""
        def fin(bits):
            if LATE:
                ng, hdr_, t2_ = derive()
            else:
                ng, hdr_, t2_ = neg, hdr, t2
            fv = b.bor(bits, b.shl(ng, 63))
            b.store(2, t2_, b.bor(hdr_, 1 << 49))
            b.store(2, b.add(t2_, 1), fv)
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
        fin(0)

    w0 = b.load(0, wi)
    w1 = b.load(0, b.add(wi, 1))
    u0 = win(w0, w1)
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
                    conv(cascade(b.shl(xm0, b.shl(b.sub(8, n), 3))), n, b.sub(n, k0), b.add(b.add(pd, n), 1), byte_k(m0, n))
                m1 = b.bor(b.shr(u1, 8), b.shl(b.shr(w2, sh), 56))
                xm1 = b.bxor(m1, X30)
                nm1 = nondigit(xm1)
                with b.if_(b.mnot(b.eq(nm1, 0))):
                    k1 = first_k(nm1)
                    chkE(byte_k(m1, k1))
                    n = b.add(k1, 8)
                    conv(b.add(b.mul(cascade(xm0), pow10(k1)), tailpart(xm1, k1)), n, b.sub(n, k0), b.add(b.add(pd, n), 1), byte_k(m1, k1))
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
                conv(b.add(b.mul(w16, pow10(k2)), tailpart(xm2, k2)), n, b.sub(n, k0), b.add(b.add(pd, n), 1), byte_k(m2, k2))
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

def replace_func(base_text, n, fn_text, label):
    lines = base_text.split('\n')
    i0 = next(i for i, l in enumerate(lines) if l.startswith(f'node $fn_{n} = Func'))
    s = i0
    while not lines[s].startswith(f'# func {n}:'):
        s -= 1
    s -= 1
    i1 = next(i for i, l in enumerate(lines) if l.startswith(f'node $fn_{n+1} = Func'))
    e = i1
    while not lines[e].startswith(f'# func {n+1}:'):
        e -= 1
    e -= 1
    new = lines[:s] + ['# ' + '-' * 93, f'# func {n}: {label} -- GENERATED by research/core3/gen_core3.py (see NOTES.md)'] + fn_text.rstrip('\n').split('\n') + [''] + lines[e:]
    return '\n'.join(new)


if __name__ == '__main__':
    out = sys.argv[1]
    opt = dict(OPT)
    for a in sys.argv[2:]:
        k, v = a.split('=')
        opt[k] = int(v)
    base = open('base0.rls').read()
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
    if opt.get('bt', 0):
        cls = bytearray(256)
        for ch in range(48, 58): cls[ch] = 1
        cls[34] = 0; cls[45] = 2; cls[123] = 3; cls[91] = 4
        for ch in range(256):
            if not (48 <= ch < 58 or ch in (34, 45, 123, 91)): cls[ch] = 5
        m = re.search(r'^data seg 3 hex "[0-9a-f]*"\n', txt, re.M)
        txt = txt[:m.end()] + f'# seg {BT_SEG}: value class table (0 string, 1 digit, 2 minus, 3 object, 4 array, 5 other) for BrTable dispatch\ndata seg {BT_SEG} hex "{cls.hex()}"\n' + txt[m.end():]
        m = re.search(r'^proof 51 .*\n', txt, re.M)
        txt = txt[:m.end()] + f'br_table 0 default=5 targets=0,1,2,3,4\nproof {BT_PROOF} rule=const_data_in_bounds target={BT_SEG} lo=0 hi=256 witness=0\n' + txt[m.end():]
    if opt.get('num', 1):
        txt = replace_func(txt, 11, build11(opt).text(), 'num_fast(pd, t | neg << 62)')
    if opt.get('ls', 0):
        txt = replace_func(txt, 10, build10(opt).text(), 'scan_leaf(sp, pos<<1|esc)')
    if opt.get('utf8', 1):
        txt = replace_func(txt, 4, build4(opt).text(), 'utf8_run(p)')
    open(out, 'w').write(txt)
