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
TAB_SEG = 4
TABP = 52
MTP = 52
MT_SEG = 4
TABP4 = 52
TABP5 = 53
LEAD_SEG = 4
PAIR_SEG = 5
TABP3 = 52
CLS_SEG = 4
TABP2 = 53
CTZ_SEG = 5

OPT = dict(unroll=4, wsw=3, lim=900000)
assert OPT['unroll'] >= 4


def build(opt):
    b = B(12, 'p')
    b.declare('len', 'pos', 't', 'dep', 'fr', 'c', 'lim')
    b.locs['sp'] = b.locs['wp'] = len(b.locs)
    b.locs['esc'] = b.locs['c']
    G, S = b.get, b.set

    def pw(k8):     # k8 = 8*k (0..56): 2^(56-8k) from table
        return b.emit('pw', 'ConstDataLoad', 'i64x1', proof=MTP, a=MT_SEG, b=b.band(k8, 56))

    def byte_at(p):
        wi = b.shr(p, 3)
        w = b.load(0, wi)
        if opt.get('mt'):
            return b.shr(b.mul(w, pw(b.shl(p, 3))), 56)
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
                with b.if_(b.eq(c, 32)):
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
                    with b.if_(b.mnot(b.eq(c, 32))):
                        b.br('W2')
                    S('wp', p0)
                # tier 1: spaces for up to wsw aligned words
                p = G('wp')
                wi = b.shr(p, 3)
                w = b.load(0, wi)
                keep = b.shl(-1, b.shl(b.band(p, 7), 3))
                for i in range(opt['wsw']):
                    if i:
                        wi = b.add(wi, 1)
                        w = b.load(0, wi)
                        ns = nonspace(w)
                    else:
                        ns = b.band(nonspace(w), keep)
                    with b.if_(b.mnot(b.eq(ns, 0))):
                        iso, k = first_k(ns)
                        pp = b.add(b.shl(wi, 3), k)
                        cc = b.band(b.shr(w, b.shl(k, 3)), 255)
                        with b.if_(b.gt(cc, 32)):
                            S('pos', pp)
                            S('c', cc)
                            b.br('WD')
                        b.br('W2')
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
        z = b.band(p, b.bxor(w, -1))
        return b.band(b.bxor(z, -1), H)

    GUARD = 900000

    def tabflag(w):
        ts = []
        for k in range(4):
            idx = b.band(b.shr(w, 16 * k) if k else w, 0xffff)
            t = b.emit('tl', 'ConstDataLoad', 'u8x1', proof=TABP, a=TAB_SEG, b=idx)
            ts.append(b.cast(t) if False else b.emit('tc', 'Cast', 'i64x1', a=t, b=0))
        return b.bor(b.bor(ts[0], ts[1]), b.bor(ts[2], ts[3]))

    def maskflags(w):
        ts = []
        for k in range(4):
            idx = b.band(b.shr(w, 16 * k) if k else w, 0xffff)
            t = b.emit('tl', 'ConstDataLoad', 'u8x1', proof=TABP, a=TAB_SEG, b=idx)
            t = b.emit('tc', 'Cast', 'i64x1', a=t, b=0)
            ts.append(b.shl(t, 2 * k) if k else t)
        return b.bor(b.bor(ts[0], ts[1]), b.bor(ts[2], ts[3]))

    def scan():
        S('sp', b.add(G('pos'), 1))
        S('esc', 0)
        with b.block('SD'):
            with b.loop('SL'):
              with b.block('BURSTB'):
                with b.block('SLOW'):
                    for i in range(opt['unroll']):
                        wi = b.add(b.shr(G('sp'), 3), i) if i else b.shr(G('sp'), 3)
                        w = b.load(0, wi)
                        if i >= opt.get('tab', 99):
                            tf = tabflag(w)
                            hitc = b.mnot(b.eq(tf, 0))
                        else:
                            hitc = None
                        if hitc is not None:
                            b.emit('ifx', 'If', 'i64x1', a=hitc, b=0)
                            b.scopes.append(None)
                        if opt.get('full'):
                            spf = maskflags(w)
                            if i == 0:
                                spf = b.band(spf, b.shl(-1, b.band(G('sp'), 7)))
                        else:
                            spf = classify(w)
                            if i == 0:
                                keep = b.shl(-1, b.shl(b.band(G('sp'), 7), 3))
                                spf = b.band(spf, keep)
                        with b.if_(b.mnot(b.eq(spf, 0))):
                            if opt.get('full'):
                                k = b.emit('ctz', 'Cast', 'i64x1', a=b.emit('ctl', 'ConstDataLoad', 'u8x1', proof=TABP2, a=CTZ_SEG, b=b.band(spf, 255)), b=0)
                            else:
                                iso, k = first_k(spf)
                            wi2 = b.add(b.shr(G('sp'), 3), i) if i else b.shr(G('sp'), 3)
                            pp = b.add(b.shl(wi2, 3), k)
                            S('sp', pp)
                            if opt.get('mt'):
                                cb = b.shr(b.mul(w, pw(b.shl(k, 3))), 56)
                            else:
                                cb = b.band(b.shr(w, b.shl(k, 3)), 255)
                            with b.if_(b.eq(cb, 34)):
                                b.br('SD')
                            if opt.get('esc', 1):
                                with b.if_(b.eq(cb, 92)):
                                    with b.if_(b.lt(b.sub(pp, G('pos')), GUARD)):
                                        esc_inline(pp)
                            b.br('SLOW')
                        if hitc is not None:
                            b.scopes.pop()
                            b.emit('endx', 'End', 'i64x1', a=0, b=0)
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
        cq = byte_at(q)
        with b.if_(b.eq(cq, 58)):
            S('pos', b.add(q, 1))
            b.else_()
            S('pos', q)
            S('c', cq)
            with b.if_(b.ltu(cq, 33)):
                ws()
            p2 = G('pos')
            with b.if_(b.mnot(b.eq(G('c'), 58))):
                err_at(p2, ERR_SYNTAX)
            S('pos', b.add(p2, 1))
        S('c', byte_at(G('pos')))

    # ---------------- value ----------------
    def number(neg):
        pos = G('pos')
        t = G('t')
        pd = b.add(pos, 1) if neg else pos
        ta = b.bor(t, 1 << 62) if neg else t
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
        with b.if_(b.lt(r, 0)):
            err(ERR_NUMBER)
        S('t', b.add(t, 1))
        S('pos', r)
        b.br('VD')

    def open_(kind):
        dep = G('dep')
        with b.if_(b.mnot(b.lt(dep, 1024))):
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
                    with b.block('VD'):
                        with b.if_(b.eq(c, 34)):
                            scan()
                            pos_s = G('pos')
                            e = G('sp')
                            ps = b.add(pos_s, 1)
                            hdr = b.bor(b.bor(TAG_STRING, b.shl(G('esc'), 48)), ps)
                            rec(TAG_STRING, hdr, b.sub(e, ps))
                            S('pos', b.add(e, 1))
                            b.br('VD')
                        if opt.get('brt'):
                            sel = b.cast(b.emit('cls', 'ConstDataLoad', 'u8x1', proof=TABP3, a=CLS_SEG, b=b.band(c, 255)))
                            for lab in ('K4', 'K3', 'K2', 'K1', 'K0'):
                                b.emit('block', 'Block', 'i64x1', a=0, b=0); b.scopes.append(lab)
                            b.emit('brt', 'BrTable', 'i64x1', a=sel, b=0)
                            b.scopes.pop(); b.emit('end', 'End', 'i64x1', a=0, b=0)
                            number(0)
                            b.scopes.pop(); b.emit('end', 'End', 'i64x1', a=0, b=0)
                            number(1)
                            b.scopes.pop(); b.emit('end', 'End', 'i64x1', a=0, b=0)
                            open_(0)
                            b.scopes.pop(); b.emit('end', 'End', 'i64x1', a=0, b=0)
                            open_(1)
                            b.scopes.pop(); b.emit('end', 'End', 'i64x1', a=0, b=0)
                        else:
                          with b.if_(b.ltu(b.sub(c, 48), 10)):
                            number(0)
                          with b.if_(b.eq(c, 45)):
                            number(1)
                          with b.if_(b.eq(c, 123)):
                            open_(0)
                          with b.if_(b.eq(c, 91)):
                            open_(1)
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
                            S('pos', b.add(pos, b.sub(5, bv)))
                            b.br('VD')
                        with b.if_(isnull):
                            rec(TAG_NULL, TAG_NULL, 0)
                            S('pos', b.add(pos, 4))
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
                            c = byte_at(pos)
                            S('c', c)
                            with b.if_(b.ltu(c, 33)):
                                ws()
                            c = G('c')
                            pos = G('pos')
                            fr = G('fr')
                            with b.if_(b.eq(c, 44)):
                                with b.if_(b.eq(b.band(fr, 6 << KSH), 0)):
                                    fr1 = b.add(fr, 1)
                                    S('fr', fr1)
                                    p1 = b.add(pos, 1)
                                    S('pos', p1)
                                    S('c', byte_at(p1))
                                    with b.if_(b.eq(b.band(fr1, 1 << KSH), 0)):
                                        key(True)
                                    b.br('VL')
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
                                S('pos', b.add(pos, 1))
                                d1 = b.sub(G('dep'), 1)
                                S('dep', d1)
                                S('fr', b.load(1, d1))
                                b.br('AL')
                            with b.if_(b.eq(c, 0)):
                                with b.if_(b.mnot(b.lt(pos, G('len')))):
                                    with b.if_(b.eq(G('dep'), 0)):
                                        b.ret(b.shl(G('t'), 1))
                                    err_at(pos, ERR_UNCLOSED)
                            err_at(pos, ERR_SYNTAX)
                    b.br('VL')
            b.br('OL')
    b.finish(-ERR_CAPACITY)
    return b


def build4(opt):
    """func 4: utf8_run(p) -> offset of the first ASCII byte at/after p ([p, result) = well-formed multi-byte
    sequences) or -1.  Fast steps: 2 x 3-byte sequences (CJK etc.), 4 x 2-byte sequences, else one sequence."""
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
                    if opt.get('u3t'):
                        l0 = b.cast(b.emit('l0', 'ConstDataLoad', 'u8x1', proof=TABP4, a=LEAD_SEG, b=b.band(v, 255)))
                        l3 = b.cast(b.emit('l3', 'ConstDataLoad', 'u8x1', proof=TABP4, a=LEAD_SEG, b=b.band(b.shr(v, 24), 255)))
                        p1 = b.cast(b.emit('p1', 'ConstDataLoad', 'u8x1', proof=TABP5, a=PAIR_SEG, b=b.band(b.shr(v, 8), 0xffff)))
                        p2 = b.cast(b.emit('p2', 'ConstDataLoad', 'u8x1', proof=TABP5, a=PAIR_SEG, b=b.band(b.shr(v, 32), 0xffff)))
                        with b.if_(b.eq(b.band(b.band(l0, l3), b.band(p1, p2)), 1)):
                            S('p', b.add(G('p'), 6))
                            b.br('IL')
                    if opt.get('u3', 1) and not opt.get('u3t'):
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
    new = lines[:s] + ['# ' + '-' * 93, f'# func {n}: {label} -- GENERATED by research/core/gen_core.py (see NOTES.md)'] + fn_text.rstrip('\n').split('\n') + [''] + lines[e:]
    return '\n'.join(new)


if __name__ == '__main__':
    out = sys.argv[1]
    opt = dict(OPT)
    for a in sys.argv[2:]:
        k, v = a.split('=')
        opt[k] = int(v)
    base = open('base.rls').read()
    txt = replace_func(base, 12, build(opt).text(), 'cap::parse(len)')
    tab = bytearray(256)
    for ch in b'"\\/bfnrt':
        tab[ch] = 1
    tab[ord('u')] = 2
    m = re.search(r'^data seg 2 hex "[0-9a-f]*"\n', txt, re.M)
    txt = txt[:m.end()] + f'# seg {ESC_SEG}: escape class table (1 simple escape char, 2 = u) for the inline escape check\ndata seg {ESC_SEG} hex "{tab.hex()}"\n' + txt[m.end():]
    if opt.get('brt'):
        cls = bytearray([4] * 256)
        for ch in b'0123456789': cls[ch] = 0
        cls[45] = 1; cls[123] = 2; cls[91] = 3
        m = re.search(r'^data seg 3 hex "[0-9a-f]*"\n', txt, re.M)
        txt = txt[:m.end()] + f'data seg {CLS_SEG} hex "{cls.hex()}"\n' + txt[m.end():]
        m = re.search(r'^proof 51 .*\n', txt, re.M)
        txt = txt[:m.end()] + 'proof 52 rule=const_data_in_bounds target=4 lo=0 hi=256 witness=0\n' + txt[m.end():]
        m = re.search(r'^data seg 4 hex .*\n', txt, re.M)
        txt = txt[:m.end()] + 'br_table 0 default=4 targets=0,1,2,3,4\n' + txt[m.end():]
    if opt.get('u3t'):
        lead = bytes(1 if (0xe1 <= v <= 0xec or v in (0xee, 0xef)) else 0 for v in range(256))
        pair = bytes(1 if ((v & 255) & 0xc0) == 0x80 and ((v >> 8) & 0xc0) == 0x80 else 0 for v in range(65536))
        m = re.search(r'^data seg 3 hex "[0-9a-f]*"\n', txt, re.M)
        txt = txt[:m.end()] + f'data seg {LEAD_SEG} hex "{lead.hex()}"\ndata seg {PAIR_SEG} hex "{pair.hex()}"\n' + txt[m.end():]
        m = re.search(r'^proof 51 .*\n', txt, re.M)
        txt = txt[:m.end()] + 'proof 52 rule=const_data_in_bounds target=4 lo=0 hi=256 witness=0\nproof 53 rule=const_data_in_bounds target=5 lo=0 hi=65536 witness=0\n' + txt[m.end():]
    if opt.get('mt'):
        pwt = b''.join((1 << (56 - 8 * k)).to_bytes(8, 'little') for k in range(8))
        m = re.search(r'^data seg 3 hex "[0-9a-f]*"\n', txt, re.M)
        txt = txt[:m.end()] + f'data seg {MT_SEG} hex "{pwt.hex()}"\n' + txt[m.end():]
        m = re.search(r'^proof 51 .*\n', txt, re.M)
        txt = txt[:m.end()] + 'proof 52 rule=const_data_in_bounds target=4 lo=0 hi=64 witness=0\n' + txt[m.end():]
    if opt.get('full'):
        sp_ = lambda v: v in (34, 92) or v < 32 or v >= 128
        t16 = bytes((1 if sp_(v & 255) else 0) | (2 if sp_(v >> 8) else 0) for v in range(65536))
        ctz = bytes(((m & -m).bit_length() - 1) if m else 0 for m in range(256))
        m = re.search(r'^data seg 3 hex "[0-9a-f]*"\n', txt, re.M)
        txt = txt[:m.end()] + f'data seg {TAB_SEG} hex "{t16.hex()}"\ndata seg {CTZ_SEG} hex "{ctz.hex()}"\n' + txt[m.end():]
        m = re.search(r'^proof 51 .*\n', txt, re.M)
        txt = txt[:m.end()] + 'proof 52 rule=const_data_in_bounds target=4 lo=0 hi=65536 witness=0\nproof 53 rule=const_data_in_bounds target=5 lo=0 hi=256 witness=0\n' + txt[m.end():]
    elif opt.get('tab', 99) < 99:
        sp_ = lambda v: v in (34, 92) or v < 32 or v >= 128
        t16 = bytes(1 if (sp_(v & 255) or sp_(v >> 8)) else 0 for v in range(65536))
        m = re.search(r'^data seg 3 hex "[0-9a-f]*"\n', txt, re.M)
        txt = txt[:m.end()] + f'data seg {TAB_SEG} hex "{t16.hex()}"\n' + txt[m.end():]
        m = re.search(r'^proof 51 .*\n', txt, re.M)
        txt = txt[:m.end()] + 'proof 52 rule=const_data_in_bounds target=4 lo=0 hi=65536 witness=0\n' + txt[m.end():]
    if opt.get('utf8', 1):
        txt = replace_func(txt, 4, build4(opt).text(), 'utf8_run(p)')
    open(out, 'w').write(txt)
