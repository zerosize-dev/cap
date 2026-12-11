#!/usr/bin/env python3
# mkpar.py OUT.rls [opt=val ...]  -- builds the cap_parse_par module: src/cap.rls (unchanged funcs 0..16, cap_parse intact)
# + func 17 fragment parser (gen_par.build(frag=True)), 18 fexport, 19 prescan, 20 patch, 21 nb, 22-24 workers, 25 stitch, 26 entry.
import sys, contextlib, re
from rb import *
import gen_core3f
from gen_core3f import build, KSH, OSH, CNTM, ROOTFR
import gen_shapes3

R0 = 1024            # dummy START records (one per unmatched closer) in front of a worker tape
HDR = 1100           # finish() header words (t, dep, fr) in the stack region (frames use < 1090)
MBL = 1104           # local meta block (stack words)
SCR = 1536           # extra tape words required after 2L: meta block w at 2L + MSTR*w
MSTR = 336
MAXM = 48
STKW = 2048
WIN = 16384
THPW = 786432        # 6 MiB: forces 2MiB-aligned mappings so MADV_HUGEPAGE can apply
SENT = 959           # sentinel frame word index (worker stack), V_j at 1024-j
MAXL = 16777200
TAG_OBJ_START = 1 << 56
M48 = (1 << 48) - 1

OPT2 = dict(popsrc=1, prof=0, thr2=262144, thr3=524288, thr4=1048576,
            f2=128, f3a=85, f3b=170,
            f4a=70, f4b=135, f4c=198, dbg=1,
            gate=2, thp=2, pop=3, dyn=1, ovh=100, beta=5, cws=14, cdig=0, cq=32, ccom=172, cdot=183, cnl=0, ccol=0, pun=16, pbl=0, sshift=11, mg=16384, snap=1, snapw=16384, coth=3, tmin=800, strgate=1)


class B2(B):
    @contextlib.contextmanager
    def loop(self, label=None, proof=51):
        if proof is None:
            self.emit('loop', 'Loop', 'i64x1', a=0, b=0)
        else:
            self.emit('loop', 'Loop', 'i64x1', proof=proof, a=0, b=0)
        self.scopes.append(label)
        try:
            yield
        finally:
            self.scopes.pop()
            self.emit('end', 'End', 'i64x1', a=0, b=0)

    def callN(self, fid, *args):
        a = [self._a(x) for x in args]
        while len(a) < 4:
            a.append('none')
        if len(args) > 2:
            self.emit('ca', 'CallArg', 'i64x1', a=a[2], b=a[3])
        return self.emit('call', 'Call', 'i64x1', a=fid, b=a[0], c=a[1])


def byte_at(b, p, slot=0):
    wi = b.shr(p, 3)
    w = b.load(slot, wi)
    sh = b.shl(b.band(p, 7), 3)
    return b.band(b.shr(w, sh), 255)


def clk(b):
    return b.emit('clk', 'SysClockGettime', 'i64x1', a=b.k(1), b=0)


def spin_recv(b, chan):
    with b.block('SPB'):
        with b.loop('SPL', None):
            r = b.emit('tr', 'ChanTryRecv', 'i64x1', a=chan, b=0)
            b.brif(b.eq(r, 1), 'SPB')
            b.br('SPL')
    return b.emit('rv', 'ChanRecvVal', 'i64x1', a=0, b=0)


def send(b, chan, v):
    return b.emit('ts', 'ChanTrySend', 'i64x1', a=chan, b=b._a(v))


# ---------------------------------------------------------------- func 18 fexport(mode, w, stop, start)
def build_fexport():
    b = B2(18, 'x')
    b.declare('mode', 'w', 'stop', 'start', 't', 'dep', 'fr', 'mb', 'd0', 'm', 'n', 'i', 'cur', 'vk', 'vc')
    G, S = b.get, b.set
    S('t', b.load(1, HDR)); S('dep', b.load(1, HDR + 1)); S('fr', b.load(1, HDR + 2))
    S('mb', MBL)
    mode = G('mode')
    r0 = b.shl(mode, 10)
    b.store(1, b.add(G('mb'), 0), b.sub(G('t'), r0))
    b.store(1, b.add(G('mb'), 1), G('stop'))
    b.store(1, b.add(G('mb'), 6), G('start'))
    b.store(1, b.add(G('mb'), 7), 0)
    with b.if_(b.eq(mode, 0)):
        S('d0', 0); S('m', 0); S('n', G('dep')); S('vk', 6); S('vc', 0)
        b.else_()
        S('cur', G('fr'))
        S('i', G('dep'))
        with b.block('FB'):
            with b.loop('FL', proof=50):
                with b.if_(b.ltu(b.shr(G('cur'), OSH), 1024)):
                    b.br('FB')
                S('i', b.sub(G('i'), 1))
                with b.if_(b.lt(G('i'), SENT)):
                    b.ret(-1)
                S('cur', b.load(1, G('i')))
                b.br('FL')
        S('d0', G('i'))
        S('m', b.shr(G('cur'), OSH))
        S('n', b.sub(G('dep'), G('i')))
        S('vk', b.band(b.shr(G('cur'), KSH), 7))
        S('vc', b.band(G('cur'), CNTM))
    with b.if_(b.gt(G('m'), MAXM)):
        b.ret(-1)
    with b.if_(b.gt(G('n'), MAXM)):
        b.ret(-1)
    mb = G('mb')
    b.store(1, b.add(mb, 2), G('m'))
    b.store(1, b.add(mb, 3), G('n'))
    b.store(1, b.add(mb, 4), G('vk'))
    b.store(1, b.add(mb, 5), G('vc'))
    # closers
    S('i', 0)
    with b.block('CB'):
        with b.loop('CL', proof=50):
            b.brif(b.mnot(b.lt(G('i'), G('m'))), 'CB')
            i2 = b.shl(G('i'), 1)
            hdr = b.load(2, i2)
            cnt = b.load(2, b.add(i2, 1))
            o = b.add(b.add(G('mb'), 8), i2)
            b.store(1, o, hdr)
            b.store(1, b.add(o, 1), cnt)
            S('i', b.add(G('i'), 1))
            b.br('CL')
    # openers: frames A[d0+1 .. dep]
    S('i', 1)
    with b.block('OB'):
        with b.loop('OL', proof=50):
            b.brif(b.mnot(b.lt(b.sub(G('i'), 1), G('n'))), 'OB')
            idx = b.add(G('d0'), G('i'))
            S('cur', b.load(1, idx))
            with b.if_(b.eq(idx, G('dep'))):
                S('cur', G('fr'))
            cur = G('cur')
            kd = b.band(b.shr(cur, KSH), 7)
            with b.if_(b.gt(kd, 1)):
                b.ret(-1)
            o = b.add(b.add(b.add(G('mb'), 8), b.shl(G('m'), 1)), b.mul(b.sub(G('i'), 1), 3))
            b.store(1, o, kd)
            b.store(1, b.add(o, 1), b.shr(cur, OSH))
            b.store(1, b.add(o, 2), b.band(cur, CNTM))
            S('i', b.add(G('i'), 1))
            b.br('OL')
    b.finish(0)
    return b


# ---------------------------------------------------------------- func 19 prescan(p0, len)
def build_prescan():
    b = B2(19, 'pc')
    b.declare('p0', 'len', 'ins0', 'i', 'ins', 'bound')
    G, S = b.get, b.set
    S('bound', b.add(G('p0'), WIN))
    with b.if_(b.lt(G('len'), G('bound'))):
        S('bound', G('len'))
    S('i', G('p0'))
    S('ins', G('ins0'))
    with b.block('PB'):
        with b.loop('PL', proof=51):
            b.brif(b.mnot(b.lt(G('i'), G('bound'))), 'PB')
            c = byte_at(b, G('i'))
            with b.if_(b.eq(G('ins'), 1)):
                with b.if_(b.eq(c, 92)):
                    S('i', b.add(G('i'), 2))
                    b.br('PL')
                with b.if_(b.eq(c, 34)):
                    S('ins', 0)
                S('i', b.add(G('i'), 1))
                b.br('PL')
            with b.if_(b.eq(c, 34)):
                S('ins', 1)
                S('i', b.add(G('i'), 1))
                b.br('PL')
            with b.if_(b.eq(c, 44)):
                b.ret(G('i'))
            S('i', b.add(G('i'), 1))
            b.br('PL')
    b.finish(-1)
    return b


# ---------------------------------------------------------------- func 20 patch(delta, nrec)
def build_patch(o={}):
    b = B2(20, 'pt')
    b.declare('delta', 'nrec', 'i', 'lim', 'n4')
    G, S = b.get, b.set
    U = o.get('pun', 1)
    S('i', 0)
    S('n4', b.sub(G('nrec'), U - 1))
    with b.block('OB'):
        with b.loop('OL', proof=50):
            b.brif(b.mnot(b.lt(G('i'), G('nrec'))), 'OB')
            S('lim', b.add(G('i'), 900000))
            with b.block('VB'):
                with b.loop('VL', proof=51):
                    b.brif(b.mnot(b.lt(G('i'), G('lim'))), 'VB')
                    if U > 1:
                        with b.if_(b.lt(G('i'), G('n4'))):
                            base = b.shl(b.add(G('i'), R0), 1)
                            for j in range(U):
                                idx = b.add(base, 2 * j) if j else base
                                h = b.load(2, idx)
                                tag = b.shr(h, 56)
                                if o.get('pbl', 0):
                                    m = b.cast(b.ltu(b.sub(tag, 1), 4))
                                    b.store(2, idx, b.add(h, b.mul(G('delta'), m)))
                                else:
                                    with b.if_(b.ltu(b.sub(tag, 1), 4)):
                                        b.store(2, idx, b.add(h, G('delta')))
                            S('i', b.add(G('i'), U))
                            b.br('VL')
                    b.brif(b.mnot(b.lt(G('i'), G('nrec'))), 'VB')
                    idx = b.shl(b.add(G('i'), R0), 1)
                    h = b.load(2, idx)
                    tag = b.shr(h, 56)
                    with b.if_(b.ltu(b.sub(tag, 1), 4)):
                        b.store(2, idx, b.add(h, G('delta')))
                    S('i', b.add(G('i'), 1))
                    b.br('VL')
            b.br('OL')
    b.finish(0)
    return b


# ---------------------------------------------------------------- func 21 nb(L, kcs, w) -> nominal start of chunk w
def build_nb(o):
    b = B2(21, 'nb')
    b.declare('L', 'kcs', 'w')
    G, S = b.get, b.set
    L, kcs, w = G('L'), G('kcs'), G('w')
    K = b.band(kcs, 7)
    cs = b.shr(kcs, 3)
    with b.if_(b.eq(w, 0)):
        b.ret(0)
    with b.if_(b.mnot(b.lt(w, K))):
        b.ret(b.add(L, 8))
    with b.if_(b.mnot(b.eq(b.band(cs, 1 << 30), 0))):
        # runtime weights (tuning): bits 0-7 / 8-15 / 16-23 = 1/256 fractions of chunk starts 1..3
        f = b.band(b.shr(cs, b.shl(b.sub(w, 1), 3)), 255)
        b.ret(b.shr(b.mul(L, f), 8))
    with b.if_(b.gt(cs, 0)):
        b.ret(b.mul(w, cs))
    tab = {2: {1: o['f2']}, 3: {1: o['f3a'], 2: o['f3b']}, 4: {1: o['f4a'], 2: o['f4b'], 3: o['f4c']}}
    for k, d in tab.items():
        for ww, f in d.items():
            with b.if_(b.mand(b.eq(K, k), b.eq(w, ww))):
                b.ret(b.shr(b.mul(L, f), 8))
    b.ret(b.shr(L, 1))
    b.finish(0)
    return b


# ---------------------------------------------------------------- workers 22..24
def build_worker(w, o={}):
    fid = 21 + w
    ctl, done = 2 * (w - 1), 2 * (w - 1) + 1
    b = B2(fid, f'w{w}')
    b.declare('srca', 'packed', 'tapa', 'L', 'K', 'kcs', 'Ns', 'Ne', 'last', 'spos', 'st', 'stop', 'r', 'nrec', 'base', 'i', 'Eb', 'nwv', 'twv', 'ts0')
    G, S = b.get, b.set
    if o['prof']:
        S('ts0', clk(b))
    packed = G('packed')
    L = b.band(packed, 0xffffff)
    S('L', L)
    S('K', b.band(b.shr(packed, 28), 7))
    cs = b.shr(packed, 32)
    S('kcs', b.bor(G('K'), b.shl(cs, 3)))
    S('last', b.cast(b.eq(b.add(w, 1), G('K'))))
    nw = b.add(b.shr(G('L'), 3), 2)
    S('nwv', nw)
    if o['thp'] == 1:
        with b.if_(b.lt(G('nwv'), THPW)):
            S('nwv', THPW)
    nwv = G('nwv')
    tw = b.shl(b.add(b.add(R0, G('L')), 128), 1)
    b.emit('r0', 'RegionNew', 'i64x1', a=0, b=nwv)
    b.emit('r1', 'RegionNew', 'i64x1', a=1, b=b.k(STKW))
    S('twv', tw)
    if o['thp']:
        with b.if_(b.lt(G('twv'), THPW)):
            S('twv', THPW)
        S('twv', b.band(b.add(G('twv'), 262143), -262144))
    with b.if_(b.lt(33554432, G('twv'))):
        S('twv', 33554432)
    tw = G('twv')
    b.emit('r2', 'RegionNew', 'i64x1', a=2, b=tw)
    if o['thp']:
        for sl, nn in (((0, nwv), (2, tw)) if o['thp'] == 1 else ((2, tw),)):
            fbm = b.emit('fbm', 'FfiBuf', 'i64x1', a=sl, b='ptr_mut', c=b.k(0), d=nn)
            b.emit('ma', 'FfiCall', 'i64x1', a=2, b=fbm, c=b.shl(nn, 3), d=b.k(14))
    def wexit(n):
        if o.get('wstage', 99) == n:
            b.emit('d0', 'RegionDrop', 'i64x1', a=0, b=0)
            b.emit('d1', 'RegionDrop', 'i64x1', a=1, b=0)
            b.emit('d2', 'RegionDrop', 'i64x1', a=2, b=0)
            b.ret(n)
    wexit(1)
    if o['prof']:
        b.store(1, MBL + 327, clk(b))
    send(b, done, 1)
    if o['pop'] and o.get('prepop'):
        # tape pages for the expected chunk size are populated while waiting for the boundaries
        tn0 = b.band(b.add(b.shr(b.mul(b.shr(G('L'), 2), b.mul(b.k(o['pop']), o['prepop'])), 8), 511), -512)
        S('i', tn0)
        with b.if_(b.lt(b.sub(tw, 2048), G('i'))):
            S('i', b.sub(tw, 2048))
        tn0 = G('i')
        fbt0 = b.emit('fbt0', 'FfiBuf', 'i64x1', a=2, b='ptr_mut', c=b.k(2048), d=tn0)
        b.emit('mt0', 'FfiCall', 'i64x1', a=2, b=fbt0, c=b.shl(tn0, 3), d=b.k(23))
    S('i', spin_recv(b, ctl))
    S('Ns', b.band(G('i'), 0x1ffffff))
    S('Ne', b.shr(G('i'), 25))
    with b.if_(b.lt(G('i'), 0)):
        S('Ns', 0)
        S('Ne', 4096)
        S('last', 0)
    eb = b.add(b.add(G('Ne'), WIN), 64)
    S('Eb', eb)
    with b.if_(b.mor(b.eq(G('last'), 1), b.lt(G('L'), G('Eb')))):
        S('Eb', G('L'))
    aw = b.shr(G('Ns'), 3)
    cnt = b.sub(b.add(b.shr(G('Eb'), 3), 1), aw)
    if o['prof']:
        b.store(1, MBL + 328, clk(b))
    if o['popsrc']:
        offp = b.band(aw, -512)
        lenp = b.add(b.sub(aw, offp), cnt)
        lenp = b.band(b.add(lenp, 511), -512)
        S('i', lenp)
        with b.if_(b.lt(b.sub(nwv, offp), G('i'))):
            S('i', b.sub(nwv, offp))
        lenp = G('i')
        fbp = b.emit('fbp', 'FfiBuf', 'i64x1', a=0, b='ptr_mut', c=offp, d=lenp)
        b.emit('mp', 'FfiCall', 'i64x1', a=2, b=fbp, c=b.shl(lenp, 3), d=b.k(23))
    if o['prof']:
        b.store(1, MBL + 329, clk(b))
    if o['pop']:
        # pre-fault the expected tape range with one madvise(MADV_POPULATE_WRITE)
        tn = b.band(b.add(b.shr(b.mul(b.sub(G('Eb'), G('Ns')), o['pop']), 4), 511), -512)   # words
        S('i', tn)
        with b.if_(b.lt(b.sub(tw, 2048), G('i'))):
            S('i', b.sub(tw, 2048))
        tn = G('i')
        fbt = b.emit('fbt', 'FfiBuf', 'i64x1', a=2, b='ptr_mut', c=b.k(2048), d=tn)
        b.emit('mt', 'FfiCall', 'i64x1', a=2, b=fbt, c=b.shl(tn, 3), d=b.k(23))
    if o['prof']:
        b.store(1, MBL + 330, clk(b))
    fb = b.emit('fb', 'FfiBuf', 'i64x1', a=0, b='ptr_mut', c=aw, d=cnt)
    b.emit('mc', 'FfiCall', 'i64x1', a=0, b=fb, c=b.add(G('srca'), b.shl(aw, 3)), d=b.shl(cnt, 3))
    wexit(2)
    if o['prof']:
        b.store(1, MBL + 320, G('ts0'))
        b.store(1, MBL + 321, clk(b))
    S('st', 0)
    S('nrec', 0)
    S('stop', b.add(G('L'), 8))
    with b.if_(b.eq(G('last'), 0)):
        S('stop', G('Ne'))
    b.emit('ls', 'RegionLease', 'i64x1', a=0, b=0)
    S('spos', b.callN(19, G('Ns'), G('L'), 0))
    with b.if_(b.lt(G('spos'), 0)):
        S('spos', b.callN(19, G('Ns'), G('L'), 1))
    b.emit('el', 'RegionEndLease', 'i64x1', a=0, b=0)
    wexit(3)
    with b.block('WK'):
        with b.if_(b.lt(G('spos'), 0)):
            S('st', 1)
            b.br('WK')
        # stack prefill: sentinel + virtual frames V_1..V_64
        b.store(1, SENT, ROOTFR)
        S('i', 1)
        with b.block('PB'):
            with b.loop('PL', proof=51):
                b.brif(b.gt(G('i'), 64), 'PB')
                b.store(1, b.sub(1024, G('i')), b.bor(b.shl(G('i'), OSH), 6 << KSH))
                S('i', b.add(G('i'), 1))
                b.br('PL')
        wexit(4)
        b.emit('ls', 'RegionLease', 'i64x1', a=0, b=0)
        S('r', b.callN(17, G('L'), G('stop'), G('spos')))
        b.emit('el', 'RegionEndLease', 'i64x1', a=0, b=0)
        if o['prof']:
            b.store(1, MBL + 322, clk(b))
        wexit(41)
        with b.if_(b.lt(G('r'), 0)):
            S('st', 2)
            b.br('WK')
        e = b.callN(18, 1, w, G('r'), G('spos'))
        with b.if_(b.lt(e, 0)):
            S('st', 3)
            b.br('WK')
    wexit(5)
    rc = 6 + (w - 1)
    mb = MBL
    with b.if_(b.mnot(b.eq(G('st'), 0))):
        b.store(1, mb + 7, G('st'))
    S('nrec', b.load(1, mb))
    with b.if_(b.mnot(b.eq(G('st'), 0))):
        S('nrec', 0)
    if o['prof']:
        b.store(1, MBL + 323, clk(b))
    fb1 = b.emit('fb', 'FfiBuf', 'i64x1', a=1, b='ptr_mut', c=b.k(mb), d=b.k(MSTR))
    b.emit('mm', 'FfiCall', 'i64x1', a=1, b=b.add(G('tapa'), b.shl(b.add(b.shl(G('L'), 1), MSTR * w), 3)), c=fb1, d=b.k(MSTR * 8))
    send(b, done, 1)
    def tail(late):
        base = spin_recv(b, ctl)
        S('base', base)
        if o['prof']:
            b.store(1, MBL + 324, clk(b))
        with b.if_(b.mand(b.mnot(b.lt(G('base'), 0)), b.eq(G('st'), 0))):
            b.callN(20, b.sub(G('base'), R0), G('nrec'))
            if o['prof']:
                b.store(1, MBL + 331, clk(b))
            with b.if_(b.gt(G('nrec'), 0)):
                fb2 = b.emit('fb', 'FfiBuf', 'i64x1', a=2, b='ptr_mut', c=b.k(R0 * 2), d=b.shl(G('nrec'), 1))
                b.emit('mm', 'FfiCall', 'i64x1', a=1, b=b.add(G('tapa'), b.shl(G('base'), 4)), c=fb2, d=b.shl(G('nrec'), 4))
        if o['prof']:
            b.store(1, MBL + 325, clk(b))
            fb3 = b.emit('fb', 'FfiBuf', 'i64x1', a=1, b='ptr_mut', c=b.k(MBL + 324), d=b.k(2))
            b.emit('mm', 'FfiCall', 'i64x1', a=1, b=b.add(G('tapa'), b.shl(b.add(b.shl(G('L'), 1), MSTR * w + 324), 3)), c=fb3, d=b.k(16))
        send(b, done, 1)
        if o.get('dn'):
            fbd = b.emit('fbd', 'FfiBuf', 'i64x1', a=2, b='ptr_mut', c=b.k(0), d=G('twv'))
            b.emit('md', 'FfiCall', 'i64x1', a=2, b=fbd, c=b.shl(G('twv'), 3), d=b.k(4))
        def rel(slot, nm):
            if o.get('nodrop'):
                return
            if o.get('hand'):
                b.emit('cs' + nm, 'ChanSend', 'i64x1', a=rc, b=slot)
            else:
                b.emit('d' + nm, 'RegionDrop', 'i64x1', a=slot, b=0)
        if o['prof']:
            rel(2, '2')
            b.store(1, MBL + 326, clk(b))
            fb4 = b.emit('fb', 'FfiBuf', 'i64x1', a=1, b='ptr_mut', c=b.k(MBL + 326), d=b.k(6))
            b.emit('mm', 'FfiCall', 'i64x1', a=1, b=b.add(G('tapa'), b.shl(b.add(b.shl(G('L'), 1), MSTR * w + 326), 3)), c=fb4, d=b.k(48))
            rel(1, '1')
        else:
            rel(1, '1')
            rel(2, '2')
        if late:
            rel(0, '0')
        if o.get('fin'):
            send(b, done, 1)
    if o.get('lsd') == 3:
        with b.if_(b.eq(G('last'), 1)):
            tail(True)
            b.ret(G('st'))
        b.emit('d0', 'RegionDrop', 'i64x1', a=0, b=0)
        tail(False)
    else:
        if o.get('hand') or o.get('hs'):
            b.emit('cs0', 'ChanSend', 'i64x1', a=rc, b=0)
        elif not o.get('lsd') and not o.get('nodrop'):
            b.emit('d0', 'RegionDrop', 'i64x1', a=0, b=0)
        tail(bool(o.get('lsd')))
    b.finish(G('st'))
    return b


# ---------------------------------------------------------------- func 25 stitch(K, L)
SC_PL = 8            # patch list at slot5 word 8 (4 words/entry)
SC_G = 1024          # global stack at slot5 word 1024 (3 words/entry)
MAXPL = 150
MAXG = 200


def build_stitch():
    # incremental: stitch(w, L): fold fragment w (w=0..K-1 in order) into the persistent state kept in slot5
    # words 4 (np), 5 (gs), 6 (tot), 7 (prev); returns base_w (>=0) or a negative error.  stitch(99, L) = final checks, returns tot.
    b = B2(25, 'st')
    b.declare('w', 'L', 'gs', 'tot', 'np', 'prev', 'mb', 'base', 'nrec', 'stop', 'm', 'n', 'vk', 'vc', 'start',
              'j', 'tk', 'ts', 'tc', 'hdr', 'cj', 'kj', 'i', 'r0')
    G, S = b.get, b.set
    with b.if_(b.eq(G('w'), 99)):
        with b.if_(b.lt(b.load(5, 7), G('L'))):
            b.ret(-9)
        with b.if_(b.mnot(b.eq(b.load(5, 5), 0))):
            b.ret(-10)
        b.ret(b.load(5, 6))
    S('gs', b.load(5, 5)); S('tot', b.load(5, 6)); S('np', b.load(5, 4)); S('prev', b.load(5, 7))
    with b.if_(b.eq(G('w'), 0)):
        S('gs', 0); S('tot', 0); S('np', 0); S('prev', 0)
    w = G('w')
    mb = b.add(b.shl(G('L'), 1), b.mul(w, MSTR))
    S('mb', mb)
    mb = G('mb')
    S('hdr', b.load(2, b.add(mb, 7)))
    with b.if_(b.mnot(b.eq(G('hdr'), 0))):
        b.ret(b.sub(-100, b.add(G('hdr'), b.mul(G('w'), 10))))
    S('nrec', b.load(2, mb))
    S('stop', b.load(2, b.add(mb, 1)))
    S('m', b.load(2, b.add(mb, 2)))
    S('n', b.load(2, b.add(mb, 3)))
    S('vk', b.load(2, b.add(mb, 4)))
    S('vc', b.load(2, b.add(mb, 5)))
    S('start', b.load(2, b.add(mb, 6)))
    S('base', 0)
    S('r0', 0)
    with b.if_(b.gt(G('w'), 0)):
        S('base', G('tot'))
        S('r0', R0)
        with b.if_(b.mnot(b.eq(G('start'), G('prev')))):
            b.ret(-2)
    b.store(5, G('w'), G('base'))
    S('tot', b.add(G('tot'), G('nrec')))
    with b.if_(b.gt(G('w'), 0)):
        with b.if_(b.gt(G('gs'), MAXG - 2 * MAXM)):
            b.ret(-3)
        S('j', 0)
        with b.block('JB'):
            with b.loop('JL', proof=50):
                b.brif(b.mnot(b.lt(G('j'), G('m'))), 'JB')
                with b.if_(b.eq(G('gs'), 0)):
                    b.ret(-4)
                S('gs', b.sub(G('gs'), 1))
                ga = b.add(SC_G, b.mul(G('gs'), 3))
                S('tk', b.load(5, ga))
                S('ts', b.load(5, b.add(ga, 1)))
                S('tc', b.load(5, b.add(ga, 2)))
                o = b.add(b.add(G('mb'), 8), b.shl(G('j'), 1))
                S('hdr', b.load(2, o))
                S('cj', b.load(2, b.add(o, 1)))
                tag = b.shr(G('hdr'), 56)
                S('kj', b.shr(tag, 1))                 # tag 1 -> 0, tag 3 -> 1
                with b.if_(b.mnot(b.mor(b.eq(tag, 1), b.eq(tag, 3)))):
                    b.ret(-5)
                with b.if_(b.mnot(b.eq(G('tk'), G('kj')))):
                    b.ret(-5)
                endg = b.sub(b.add(G('base'), b.band(G('hdr'), M48)), R0)
                with b.if_(b.mnot(b.lt(G('np'), MAXPL))):
                    b.ret(-6)
                pa = b.add(SC_PL, b.shl(G('np'), 2))
                b.store(5, pa, G('ts'))
                b.store(5, b.add(pa, 1), endg)
                b.store(5, b.add(pa, 2), b.add(G('tc'), G('cj')))
                b.store(5, b.add(pa, 3), G('kj'))
                S('np', b.add(G('np'), 1))
                S('j', b.add(G('j'), 1))
                b.br('JL')
        with b.if_(b.eq(G('gs'), 0)):
            with b.if_(b.mnot(b.eq(G('vc'), 0))):
                b.ret(-7)
            b.else_()
            ga = b.add(SC_G, b.mul(b.sub(G('gs'), 1), 3))
            with b.if_(b.mnot(b.eq(G('vk'), 6))):
                with b.if_(b.mnot(b.eq(G('vk'), b.load(5, ga)))):
                    b.ret(-8)
            b.store(5, b.add(ga, 2), b.add(b.load(5, b.add(ga, 2)), G('vc')))
    # push openers
    S('i', 0)
    with b.block('IB'):
        with b.loop('IL', proof=50):
            b.brif(b.mnot(b.lt(G('i'), G('n'))), 'IB')
            o = b.add(b.add(b.add(G('mb'), 8), b.shl(G('m'), 1)), b.mul(G('i'), 3))
            with b.if_(b.mnot(b.lt(G('gs'), MAXG))):
                b.ret(-3)
            ga = b.add(SC_G, b.mul(G('gs'), 3))
            b.store(5, ga, b.load(2, o))
            b.store(5, b.add(ga, 1), b.sub(b.add(G('base'), b.load(2, b.add(o, 1))), G('r0')))
            b.store(5, b.add(ga, 2), b.load(2, b.add(o, 2)))
            S('gs', b.add(G('gs'), 1))
            S('i', b.add(G('i'), 1))
            b.br('IL')
    b.store(5, 7, G('stop')); b.store(5, 5, G('gs')); b.store(5, 6, G('tot')); b.store(5, 4, G('np'))
    b.finish(G('base'))
    return b



CUM = 2048           # slot5: cumulative predicted-cost array (one entry per 1<<sshift source bytes)
BND = 610            # slot5: chunk boundaries B_0..B_K


def build_sample(o):
    # sample(L): sampled cost model.  Every (1<<sshift) bytes, classify the aligned 8-byte word (whitespace / digit / quote / comma)
    # and accumulate a predicted parse cost (units 1/16 ns).  cum[i] = predicted cost of bytes [0, (i+1)<<sshift).  Returns total.
    b = B2(28, 'sm')
    b.declare('L', 'i', 'n', 'acc', 'w', 'x', 'c', 'lo7', 'ws', 'dg', 'q', 'cm', 'dt', 'nl', 'co', 'gq', 'gn', 'nlc', 'gh', 'oth')
    G, S = b.get, b.set
    MM = M
    ONES = 0x0101010101010101
    def cnt(z):
        return b.shr(b.mul(b.shr(z, 7), ONES), 56)
    def zmask(x):      # 0x80 in bytes of x that are zero (exact)
        return b.band(b.bxor(b.bor(b.bor(b.add(b.band(x, MM), MM), x), MM), -1), H)
    S('n', b.add(b.shr(G('L'), o['sshift']), 1))
    S('i', 0)
    S('acc', 0)
    S('gq', 0)
    S('gn', 0)
    S('gh', 0)
    with b.block('SB'):
        with b.loop('SL', proof=51):
            b.brif(b.mnot(b.lt(G('i'), G('n'))), 'SB')
            S('w', b.load(0, b.shl(G('i'), o['sshift'] - 3)))
            w = G('w')
            S('lo7', b.band(w, MM))
            lo7 = G('lo7')
            S('cm', cnt(zmask(b.bxor(w, 0x2c2c2c2c2c2c2c2c))))
            S('q', cnt(zmask(b.bxor(w, 0x2222222222222222))))
            if o['cdot']:
                S('dt', cnt(zmask(b.bxor(w, 0x2e2e2e2e2e2e2e2e))))
            else:
                S('dt', 0)
            S('nlc', cnt(zmask(b.bxor(w, 0x0a0a0a0a0a0a0a0a))))
            if o['cnl']:
                S('nl', G('nlc'))
            else:
                S('nl', 0)
            if o['ccol']:
                S('co', cnt(zmask(b.bxor(w, 0x3a3a3a3a3a3a3a3a))))
            else:
                S('co', 0)
            t = b.add(lo7, 0x5f5f5f5f5f5f5f5f)
            wsf = b.bxor(b.band(b.bor(t, w), H), H)
            S('ws', cnt(wsf))
            g30 = b.add(lo7, 0x5050505050505050)
            g3a = b.add(lo7, 0x4646464646464646)
            dgf = b.band(b.band(g30, b.bxor(b.bor(g3a, w), -1)), H)
            S('dg', cnt(dgf))
            S('oth', b.sub(b.sub(b.sub(b.sub(b.sub(8, G('ws')), G('dg')), G('q')), G('cm')), G('dt')))
            c = b.add(b.mul(G('oth'), o['coth']), b.add(b.add(b.mul(G('ws'), o['cws']), b.mul(G('dg'), o['cdig'])), b.add(b.add(b.mul(G('q'), o['cq']), b.mul(G('cm'), o['ccom'])), b.add(b.mul(G('dt'), o['cdot']), b.add(b.mul(G('nl'), o['cnl']), b.mul(G('co'), o['ccol']))))))
            S('acc', b.add(G('acc'), b.shl(c, o['sshift'] - 3)))
            S('gh', b.add(G('gh'), G('nlc')))
            S('gq', b.add(G('gq'), G('q')))
            S('gn', b.add(G('gn'), b.add(G('cm'), G('dt'))))
            b.store(5, b.add(CUM, G('i')), G('acc'))
            S('i', b.add(G('i'), 1))
            b.br('SL')
    # density gate: parallel pays only on number-dense docs (numeric separators > 2x quotes, > 0.3 per sampled word);
    # string-dense docs are fast sequentially and mis-speculate string state at chunk boundaries.
    g1 = b.cast(b.lt(b.shl(G('gq'), 1), G('gn')))
    g2 = b.cast(b.lt(b.mul(G('n'), 3), b.mul(G('gn'), 10)))
    # newline-anchored string docs: parallel when the predicted sequential time exceeds tmin us and newlines are dense enough for a boundary to snap
    # (estimated newline count * snapw >= 4 * L)
    b.store(5, 3, G('gh'))
    b.store(5, 601, b.band(g1, g2))
    if o['dbg']:
        b.store(5, 600, b.emit('div', 'Div', 'i64x1', a=G('acc'), b=b.k(16000)))
    nlest = b.shl(G('gh'), o['sshift'] - 3)
    g3 = b.cast(b.mnot(b.lt(b.mul(nlest, o['snapw']), b.shl(G('L'), 2))))
    g4 = b.cast(b.mnot(b.lt(G('acc'), o['tmin'] * 16000)))
    gs = b.shl(b.band(b.band(g3, g4), o['strgate']), 1)
    b.finish(b.bor(b.band(g1, g2), gs))
    return b


def build_bounds(o):
    # bounds(L, K): equalise predicted finish time.  main: C(B1); worker j: C(B_{j+1}) - C(B_j) + beta*bytes + ovh.
    # Writes B_1..B_{K-1} to slot5[BND+j].  Returns 0 ok, -1 degenerate (caller uses the static split).
    b = B2(29, 'bd')
    b.declare('L', 'K', 'n', 'tot', 'T', 'x', 'j', 'lo', 'hi', 'm', 'v', 'prev', 'it', 'b1', 'cx', 'tgt')
    G, S = b.get, b.set
    OV = o['ovh'] * 16000
    BETA = o['beta']
    sh = o['sshift']
    S('n', b.add(b.shr(G('L'), sh), 1))
    S('tot', b.load(5, b.add(CUM, b.sub(G('n'), 1))))

    def bsearch(target, usebeta):
        # smallest sample index lo with cum'[lo] >= target; cum'[i] = cum[i] + BETA*((i+1)<<sh) if usebeta
        S('lo', 0)
        S('hi', G('n'))
        with b.block('BB'):
            with b.loop('BL', proof=50):
                b.brif(b.mnot(b.lt(G('lo'), G('hi'))), 'BB')
                S('m', b.shr(b.add(G('lo'), G('hi')), 1))
                S('cx', b.load(5, b.add(CUM, G('m'))))
                if usebeta:
                    S('cx', b.add(G('cx'), b.mul(b.shl(b.add(G('m'), 1), sh), BETA)))
                with b.if_(b.lt(G('cx'), target)):
                    S('lo', b.add(G('m'), 1))
                    b.else_()
                    S('hi', G('m'))
                b.br('BL')

    # T = (C(L) + beta*(L-B1) + (K-1)*ovh) / K, B1 = C^-1(T): fixed point, 3 rounds starting from B1 = 0
    S('b1', 0)
    S('it', 0)
    S('T', 0); S('lo', 0); S('hi', 0); S('m', 0); S('cx', 0); S('v', 0)
    with b.block('IB'):
        with b.loop('IL', proof=50):
            b.brif(b.mnot(b.lt(G('it'), 3)), 'IB')
            num = b.add(b.add(G('tot'), b.mul(b.sub(G('L'), G('b1')), BETA)), b.mul(b.sub(G('K'), 1), OV))
            S('T', b.emit('div', 'Div', 'i64x1', a=num, b=G('K')))
            bsearch(G('T'), False)
            S('b1', b.shl(G('lo'), sh))
            S('it', b.add(G('it'), 1))
            b.br('IL')
    with b.if_(b.lt(G('T'), OV + 1000)):
        b.ret(-1)
    # worker boundaries on cum'
    S('prev', 0)
    S('j', 1)
    S('x', 0)
    with b.block('JB'):
        with b.loop('JL', proof=50):
            b.brif(b.mnot(b.lt(G('j'), G('K'))), 'JB')
            with b.if_(b.eq(G('j'), 1)):
                S('v', G('b1'))
                S('x', b.add(G('T'), b.mul(G('v'), BETA)))        # C'(B1) = T + beta*B1
                b.else_()
                S('x', b.add(G('x'), b.sub(G('T'), OV)))
                bsearch(G('x'), True)
                S('v', b.shl(G('lo'), sh))
            with b.if_(b.lt(G('v'), b.add(G('prev'), o['mg']))):
                S('v', b.add(G('prev'), o['mg']))
            with b.if_(b.lt(b.sub(b.sub(G('L'), o['mg']), b.mul(b.sub(G('K'), G('j')), o['mg'])), G('v'))):
                b.ret(-1)
            b.store(5, b.add(BND, G('j')), G('v'))
            S('prev', G('v'))
            S('j', b.add(G('j'), 1))
            b.br('JL')
    b.finish(0)
    return b



def build_snap(o):
    # snap(L, K): move each chunk boundary B_j (j=1..K-1, slot5[BND+j]) forward to just after the next raw '\n' (0x0A can never occur inside a valid
    # JSON string, so the string state there is exactly "outside").  Window o['snapw'] bytes; a boundary with no newline in the window (or that would
    # squeeze a chunk below mg) is left alone.  Returns the number of boundaries NOT snapped.
    b = B2(30, 'sn')
    b.declare('L', 'K', 'j', 'v', 'nx', 'wi', 'we', 'm', 'w', 'x', 'lb', 'pos', 'bad', 'lim', 'first')
    G, S = b.get, b.set
    MM = M
    ONES = 0x0101010101010101
    def cnt(z):
        return b.shr(b.mul(b.shr(z, 7), ONES), 56)
    def zmask(x):
        return b.band(b.bxor(b.bor(b.bor(b.add(b.band(x, MM), MM), x), MM), -1), H)
    S('bad', 0)
    S('j', 1)
    with b.block('JB'):
        with b.loop('JL', proof=50):
            b.brif(b.mnot(b.lt(G('j'), G('K'))), 'JB')
            S('v', b.load(5, b.add(BND, G('j'))))
            S('nx', b.load(5, b.add(BND, b.add(G('j'), 1))))
            S('lim', b.sub(G('L'), o['mg']))
            with b.if_(b.lt(b.sub(G('nx'), o['mg']), G('lim'))):
                S('lim', b.sub(G('nx'), o['mg']))
            S('wi', b.shr(G('v'), 3))
            S('we', b.shr(b.add(G('v'), o['snapw']), 3))
            with b.if_(b.lt(b.shr(b.sub(G('L'), 1), 3), G('we'))):
                S('we', b.shr(b.sub(G('L'), 1), 3))
            S('pos', -1)
            S('first', 1)
            with b.block('WB'):
                with b.loop('WL', proof=51):
                    b.brif(b.gt(G('wi'), G('we')), 'WB')
                    S('w', b.load(0, G('wi')))
                    S('m', zmask(b.bxor(G('w'), 0x0a0a0a0a0a0a0a0a)))
                    with b.if_(b.eq(G('first'), 1)):
                        S('m', b.band(G('m'), b.shl(-1, b.shl(b.band(G('v'), 7), 3))))
                        S('first', 0)
                    with b.if_(b.mnot(b.eq(G('m'), 0))):
                        S('lb', b.band(G('m'), b.neg(G('m'))))
                        S('pos', b.add(b.shl(G('wi'), 3), cnt(b.band(b.sub(G('lb'), 1), H))))
                        b.br('WB')
                    S('wi', b.add(G('wi'), 1))
                    b.br('WL')
            S('x', b.add(G('pos'), 1))
            with b.if_(b.mor(b.lt(G('pos'), 0), b.lt(G('lim'), G('x')))):
                S('bad', b.add(G('bad'), 1))
                b.else_()
                b.store(5, b.add(BND, G('j')), G('x'))
            S('j', b.add(G('j'), 1))
            b.br('JL')
    b.finish(G('bad'))
    return b

# ---------------------------------------------------------------- func 26 entry
def build_entry(o):
    b = B2(26, 'en')
    b.declare('lenx', 'srca', 'tapa', 'L', 'cs', 'K', 'kcs', 'h1', 'h2', 'h3', 'r0', 'res', 'w', 'e', 'bw', 'np', 'sg', 'ok', 'sf')
    G, S = b.get, b.set
    for hh in ('h1', 'h2', 'h3', 'res', 'e'):
        S(hh, 0)
    if o['prof']:
        b.store(1, 1899, clk(b))
    S('L', b.band(G('lenx'), 0xffffffff))
    S('cs', b.shr(G('lenx'), 32))
    L = G('L')
    S('K', 1)
    with b.if_(b.gt(G('cs'), 0)):
        with b.if_(b.eq(b.band(G('cs'), 1 << 30), 0)):
            k = b.emit('div', 'Div', 'i64x1', a=b.sub(b.add(L, G('cs')), 1), b=G('cs'))
            S('K', k)
            with b.if_(b.gt(G('K'), 4)):
                S('K', 4)
            b.else_()
            S('K', 4)
        b.else_()
        with b.if_(b.mnot(b.lt(L, o['thr2']))):
            S('K', 2)
        with b.if_(b.mnot(b.lt(L, o['thr3']))):
            S('K', 3)
        with b.if_(b.mnot(b.lt(L, o['thr4']))):
            S('K', 4)
    S('kcs', b.bor(G('K'), b.shl(G('cs'), 3)))
    # eligibility (anything doubtful -> plain cap::parse, which also produces all the error codes)
    S('ok', b.cast(b.lt(1, G('K'))))
    with b.if_(b.gt(L, MAXL)):
        S('ok', 0)
    with b.if_(b.lt(b.rlen(0), b.add(b.shr(L, 3), 2))):
        S('ok', 0)
    with b.if_(b.lt(b.rlen(2), b.add(b.shl(L, 1), SCR))):
        S('ok', 0)
    with b.if_(b.eq(G('ok'), 1)):
        tailw = b.load(0, b.shr(L, 3))
        with b.if_(b.mnot(b.eq(b.shr(tailw, b.shl(b.band(L, 7), 3)), 0))):
            S('ok', 0)
    with b.if_(b.eq(G('ok'), 0)):
        r = b.callN(12, L)
        if o['dbg']:
            b.store(1, 2040, 0)
        b.ret(r)
    b.emit('rn', 'RegionNew', 'i64x1', a=5, b=b.add(b.shr(L, o['sshift']), 4160))
    if o['dyn'] and o.get('gate2', 1):
        with b.if_(b.eq(G('cs'), 0)):
            with b.if_(b.eq(b.callN(28, L), 0)):
                S('sf', b.load(5, 600))
                S('e', b.load(5, 3))
                b.emit('rd', 'RegionDrop', 'i64x1', a=5, b=0)
                r = b.callN(12, L)
                if o['dbg']:
                    b.store(1, 2040, 0)
                    b.store(1, 2041, -50)
                    b.store(1, 2035, G('sf'))
                    b.store(1, 2034, G('e'))
                b.ret(r)
    if o.get('stage', 99) == 0:
        b.emit('rd', 'RegionDrop', 'i64x1', a=5, b=0)
        b.ret(0)
    # spawn
    for w in (1, 2, 3):
        with b.if_(b.lt(w, G('K'))):
            packed = b.bor(b.bor(b.bor(L, w << 24), b.shl(G('K'), 28)), b.shl(G('cs'), 32))
            tp_, sa_ = G('tapa'), G('srca')
            if o.get('nosp') == w:
                S(f'h{w}', -11)
            else:
                b.emit('ca', 'CallArg', 'i64x1', a=tp_, b='none')
                h = b.emit('h', 'TaskSpawn', 'i64x1', a=21 + w, b=sa_, c=packed)
                S(f'h{w}', h)
    def stage(n):
        if o.get('stage', 99) == n:
            for w in (1, 2, 3):
                with b.if_(b.lt(w, G('K'))):
                    send(b, 2 * (w - 1), -1)
            for w in (1, 2, 3):
                with b.if_(b.lt(w, G('K'))):
                    b.emit('j', 'TaskJoin', 'i64x1', a=G(f'h{w}'), b=0)
            b.emit('rd', 'RegionDrop', 'i64x1', a=5, b=0)
            b.ret(n)
    def abort_block(code):
        for w in (1, 2, 3):
            with b.if_(b.lt(w, G('K'))):
                with b.if_(b.mnot(b.lt(G(f'h{w}'), 0))):
                    spin_recv(b, 2 * (w - 1) + 1)
                    send(b, 2 * (w - 1), -1)
                    spin_recv(b, 2 * (w - 1) + 1)
                    send(b, 2 * (w - 1), -1)
                    if o.get('hs'):
                        b.emit('cr', 'ChanRecv', 'i64x1', a=6 + (w - 1), b=6)
                        b.emit('rd6', 'RegionDrop', 'i64x1', a=6, b=0)
        for w in (1, 2, 3):
            with b.if_(b.lt(w, G('K'))):
                with b.if_(b.mnot(b.lt(G(f'h{w}'), 0))):
                    b.emit('j', 'TaskJoin', 'i64x1', a=G(f'h{w}'), b=0)
        b.emit('rd', 'RegionDrop', 'i64x1', a=5, b=0)
        if o['dbg']:
            b.store(1, 2040, 2)
            b.store(1, 2041, code)
        b.ret(b.callN(12, L))
    # a failed TaskSpawn (-EAGAIN etc.) must never hang: abort the workers that did start and run the sequential parser
    S('sf', 0)
    for w in (1, 2, 3):
        with b.if_(b.lt(w, G('K'))):
            with b.if_(b.lt(G(f'h{w}'), 0)):
                S('sf', 1)
    with b.if_(b.eq(G('sf'), 1)):
        abort_block(-7)
    if o['prof']:
        b.store(1, 1897, clk(b))
    # chunk boundaries B_0..B_K in slot5[BND..]: sampled cost model (default policy) or the static table
    S('e', -1)
    if o['dyn']:
        with b.if_(b.eq(G('cs'), 0)):
            if not o.get('gate2', 1):
                b.callN(28, L)
            S('e', b.callN(29, L, G('K')))
    with b.if_(b.lt(G('e'), 0)):
        for j in range(0, 5):
            b.store(5, BND + j, b.callN(21, L, G('kcs'), j))
        b.else_()
        b.store(5, BND, 0)
        b.store(5, BND + 4, b.add(L, 8))
        with b.if_(b.eq(G('K'), 2)):
            b.store(5, BND + 2, b.add(L, 8))
        with b.if_(b.eq(G('K'), 3)):
            b.store(5, BND + 3, b.add(L, 8))
    if o['snap']:
        S('sf', 0)
        with b.if_(b.mor(b.lt(0, b.load(5, 3)), b.gt(G('cs'), 0))):
            S('sf', b.callN(30, L, G('K')))
        if o.get('snapabort', 1):
            # default policy, string-dense doc (not covered by the numeric gate) with a boundary that could not be anchored: the string-state
            # speculation would fail -> abort now (workers are still waiting for their boundaries) instead of after the parse
            with b.if_(b.mand(b.eq(G('cs'), 0), b.mand(b.lt(0, G('sf')), b.eq(b.load(5, 601), 0)))):
                abort_block(-8)
    if o['dbg']:
        for j in (1, 2, 3):
            b.store(1, 2035 + j, b.load(5, BND + j))
        b.store(1, 2039, G('sf'))
        b.store(1, 2035, b.load(5, 600))
        b.store(1, 2034, b.load(5, 3))
    if o['prof']:
        b.store(1, 1898, clk(b))
    for w in (1, 2, 3):
        with b.if_(b.lt(w, G('K'))):
            spin_recv(b, 2 * (w - 1) + 1)
    for w in (1, 2, 3):
        with b.if_(b.lt(w, G('K'))):
            send(b, 2 * (w - 1), b.bor(b.load(5, BND + w), b.shl(b.load(5, BND + w + 1), 25)))
    if o['prof']:
        b.store(1, 1900, clk(b))
    stage(1)
    S('r0', b.callN(17, L, b.load(5, BND + 1), 0))
    stage(2)
    if o['prof']:
        b.store(1, 1901, clk(b))
    b.store(1, MBL + 7, 0)
    with b.if_(b.lt(G('r0'), 0)):
        b.store(1, MBL + 7, 2)
        b.else_()
        e = b.callN(18, 0, 0, G('r0'), 0)
        with b.if_(b.lt(e, 0)):
            b.store(1, MBL + 7, 3)
    S('e', 0)
    with b.block('MB'):
        with b.loop('ML', proof=51):
            b.brif(b.mnot(b.lt(G('e'), MSTR)), 'MB')
            b.store(2, b.add(b.shl(L, 1), G('e')), b.load(1, b.add(MBL, G('e'))))
            S('e', b.add(G('e'), 1))
            b.br('ML')
    stage(3)
    if o['prof']:
        b.store(1, 1902, clk(b))
    # incremental stitch: fold fragment w as soon as it is exported, release its worker immediately
    S('res', b.callN(25, 0, L))
    S('np', 0)
    S('bw', 0)
    for w in (1, 2, 3):
        with b.if_(b.lt(w, G('K'))):
            with b.if_(b.lt(G('res'), 0)):
                send(b, 2 * (w - 1), -1)
                b.else_()
                spin_recv(b, 2 * (w - 1) + 1)
                S('e', b.callN(25, w, L))
                with b.if_(b.lt(G('e'), 0)):
                    S('res', G('e'))
                    send(b, 2 * (w - 1), -1)
                    b.else_()
                    send(b, 2 * (w - 1), b.load(5, w))
                    S('np', b.bor(G('np'), 1 << w))
                if o.get('hs'):
                    b.emit('cr', 'ChanRecv', 'i64x1', a=6 + (w - 1), b=6)
                    b.emit('rd6', 'RegionDrop', 'i64x1', a=6, b=0)
                    S('bw', b.bor(G('bw'), 1 << w))
    with b.if_(b.mnot(b.lt(G('res'), 0))):
        S('res', b.callN(25, 99, L))
    if o['prof']:
        b.store(1, 1903, clk(b))
    if o.get('hs'):
        for w in (1, 2, 3):
            with b.if_(b.lt(w, G('K'))):
                with b.if_(b.eq(b.band(G('bw'), 1 << w), 0)):
                    b.emit('cr', 'ChanRecv', 'i64x1', a=6 + (w - 1), b=6)
                    b.emit('rd6', 'RegionDrop', 'i64x1', a=6, b=0)
    # wait for the copy-out of every released worker; join the finished ones while the later ones are still copying out
    for w in (1, 2, 3):
        with b.if_(b.lt(w, G('K'))):
            with b.if_(b.mnot(b.eq(b.band(G('np'), 1 << w), 0))):
                spin_recv(b, 2 * (w - 1) + 1)
            if o.get('pj'):
                with b.if_(b.lt(w + 1, G('K'))):
                    b.emit('j', 'TaskJoin', 'i64x1', a=G(f'h{w}'), b=0)
    if o['prof']:
        b.store(1, 1904, clk(b))
        for w in (1, 2, 3):
            for k in range(6):
                b.store(1, 1910 + 8 * w + k, b.load(2, b.add(b.shl(L, 1), MSTR * w + 320 + k)))
    with b.if_(b.mnot(b.lt(G('res'), 0))):
        # apply cross-fragment links
        S('np', b.load(5, 4))
        S('e', 0)
        with b.block('AB'):
            with b.loop('AL', proof=51):
                b.brif(b.mnot(b.lt(G('e'), G('np'))), 'AB')
                pa = b.add(SC_PL, b.shl(G('e'), 2))
                sg = b.load(5, pa)
                eg = b.load(5, b.add(pa, 1))
                cn = b.load(5, b.add(pa, 2))
                kd = b.load(5, b.add(pa, 3))
                k2 = b.shl(kd, 57)
                b.store(2, b.shl(sg, 1), b.bor(b.add(TAG_OBJ_START, k2), eg))
                b.store(2, b.add(b.shl(sg, 1), 1), cn)
                b.store(2, b.shl(eg, 1), b.bor(b.add(2 << 56, k2), sg))
                S('e', b.add(G('e'), 1))
                b.br('AL')
    if o['prof']:
        b.store(1, 1905, clk(b))
    for w in (1, 2, 3):
        with b.if_(b.lt(w, G('K'))):
            if o.get('pj'):
                with b.if_(b.eq(w + 1, G('K'))):
                    b.emit('j', 'TaskJoin', 'i64x1', a=G(f'h{w}'), b=0)
            else:
                if o.get('fin'):
                    spin_recv(b, 2 * (w - 1) + 1)
                b.emit('j', 'TaskJoin', 'i64x1', a=G(f'h{w}'), b=0)
    if o['prof']:
        b.store(1, 1906, clk(b))
        for w in (1, 2, 3):
            b.store(1, 1910 + 8 * w + 6, b.load(2, b.add(b.shl(L, 1), MSTR * w + 326)))
            for j in range(1, 6):
                b.store(1, 1950 + 6 * w + j, b.load(2, b.add(b.shl(L, 1), MSTR * w + 326 + j)))
    if o.get('hand'):
        for w in (1, 2, 3):
            with b.if_(b.lt(w, G('K'))):
                for j in range(3):
                    b.emit('cr', 'ChanRecv', 'i64x1', a=6 + (w - 1), b=6)
                    b.emit('rd6', 'RegionDrop', 'i64x1', a=6, b=0)
    if o['prof']:
        b.store(1, 1907, clk(b))
    b.emit('rd', 'RegionDrop', 'i64x1', a=5, b=0)
    if o['prof']:
        b.store(1, 1908, clk(b))
    with b.if_(b.mnot(b.lt(G('res'), 0))):
        if o['dbg']:
            b.store(1, 2040, 1)
        b.ret(b.shl(G('res'), 1))
    if o['dbg']:
        b.store(1, 2040, 2)
        b.store(1, 2041, G('res'))
    b.ret(b.callN(12, L))
    b.finish(0)
    return b


def build_dbg():
    b = B2(27, 'db')
    b.declare('len', 'stop', 'spos', 'i')
    G, S = b.get, b.set
    b.store(1, SENT, ROOTFR)
    S('i', 1)
    with b.block('PB'):
        with b.loop('PL', proof=51):
            b.brif(b.gt(G('i'), 64), 'PB')
            b.store(1, b.sub(1024, G('i')), b.bor(b.shl(G('i'), OSH), 6 << KSH))
            S('i', b.add(G('i'), 1))
            b.br('PL')
    with b.if_(b.eq(G('spos'), 7777)):
        b.ret(b.callN(12, G('len')))
    b.ret(b.callN(17, G('len'), G('stop'), G('spos')))
    b.finish(0)
    return b


def assemble(o):
    sopt = dict(gen_shapes3.OPT)
    base, _lays = gen_shapes3.make(sopt)
    lines = base.split('\n')
    out = []
    funcs = [build(dict(sopt, probes=o.get('probes', 0)), frag=True, fid=17, pre='f'), build_fexport(), build_prescan(), build_patch(o), build_nb(o)]
    funcs += [build_worker(w, o) for w in (1, 2, 3)]
    funcs += [build_stitch(), build_entry(o), build_dbg(), build_sample(o), build_bounds(o), build_snap(o)]
    ftxt = '\n'.join(f.text(f'# func {f.fid}: generated by research/par/mkpar.py') for f in funcs)
    sigs = {30: 2, 28: 1, 29: 2, 27: 3, 17: 3, 18: 4, 19: 3, 20: 2, 21: 3, 22: 3, 23: 3, 24: 3, 25: 2, 26: 3}
    pn = 100
    extra = []
    extra.append('ffi 0 lib="libc.so.6" sym="memcpy" params=ptr_mut,i64,i64 ret=i64 worker_safe=true')
    extra.append('ffi 1 lib="libc.so.6" sym="memmove" params=i64,ptr_mut,i64 ret=i64 worker_safe=true')
    extra.append('ffi 2 lib="libc.so.6" sym="madvise" params=ptr_mut,i64,i64 ret=i64 worker_safe=true')
    chans = [f'chan {c} cap=4 kind=i64' for c in range(6)]
    if o.get('hand') or o.get('hs'):
        chans += [f'chan {6 + c} cap=4 kind=region:i64 max=33554432' for c in range(3)]
    extra.append('export region par.scr 5')
    if o.get('hand') or o.get('hs'):
        extra.append('export region par.rcv 6')
    extra.append('export func cap::parse_par 26')
    extra.append('c_export 3 func=26 sym="cap_parse_par" params=buf_ro(0),buf_mut(1),buf_mut(2),i64,i64,i64 ret=i64')
    prf = []
    extra.append('c_export 4 func=27 sym="frag_dbg" params=buf_ro(0),buf_mut(1),buf_mut(2),i64,i64,i64 ret=i64')
    prf.append(f'proof {pn} rule=region_decl target=5 lo=0 hi=1048576 witness=i64:plain'); pn += 1
    if o.get('hand') or o.get('hs'):
        prf.append(f'proof {pn} rule=region_decl target=6 lo=0 hi=33554432 witness=i64:plain'); pn += 1
    for f, n in sigs.items():
        prf.append(f'proof {pn} rule=func_sig target={f} lo={n} hi={",".join(["i64"] * n)} witness=i64'); pn += 1
    eff = {17: [(0, 'leased'), (1, 'owned'), (2, 'owned')], 18: [(1, 'owned'), (2, 'owned')], 19: [(0, 'leased')],
           20: [(2, 'owned')], 21: [], 22: [(0, 'moved'), (1, 'moved'), (2, 'moved')], 23: [(0, 'moved'), (1, 'moved'), (2, 'moved')],
           28: [(0, 'leased'), (5, 'owned')], 30: [(0, 'leased'), (5, 'owned')], 29: [(5, 'owned')], 24: [(0, 'moved'), (1, 'moved'), (2, 'moved')], 25: [(2, 'owned'), (5, 'owned')],
           26: [(0, 'leased'), (1, 'owned'), (2, 'owned'), (5, 'moved')] + ([(6, 'moved')] if (o.get('hand') or o.get('hs')) else []), 27: [(0, 'leased'), (1, 'owned'), (2, 'owned')]}
    for f, lst in eff.items():
        if not lst:
            prf.append(f'proof {pn} rule=func_region_effect func={f} slot=none pre=owned post=owned'); pn += 1
        for s, st in lst:
            post = 'owned' if (o.get('nodrop') and f in (22, 23, 24)) else st
            prf.append(f'proof {pn} rule=func_region_effect func={f} slot={s} pre={st} post={post}'); pn += 1
    for l in lines:
        if l.startswith('cap NONE'):
            l = 'cap TASK|DIVERGE|FFI|CLOCK' if o['prof'] else 'cap TASK|DIVERGE|FFI'
        if l.startswith('output $fn_12'):
            out.append(ftxt)
        out.append(l)
        if l.startswith('c_export 2'):
            out.extend(extra)
        if l.startswith('proof 51 '):
            out.extend(prf)
            out.extend(chans)
    return '\n'.join(out)


if __name__ == '__main__':
    o = dict(OPT2)
    for a in sys.argv[2:]:
        k, v = a.split('=')
        o[k] = int(v)
    open(sys.argv[1], 'w').write(assemble(o))
