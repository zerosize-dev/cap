#!/usr/bin/env python3
# mkpar.py OUT.rls [opt=val ...]  -- builds the cap_parse_par module: src/cap.rls (unchanged funcs 0..16, cap_parse intact)
# + func 17 fragment parser (gen_par.build(frag=True)), 18 fexport, 19 prescan, 20 patch, 21 nb, 22-24 workers, 25 stitch, 26 entry.
import sys, contextlib, re
from rb import *
import gen_par
from gen_par import build, OPT, KSH, OSH, CNTM, ROOTFR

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

OPT2 = dict(pop=3, popsrc=1, prof=0, thp=0, thr2=262144, thr3=524288, thr4=1048576,
            f2=128, f3a=85, f3b=170,
            f4a=70, f4b=135, f4c=198, dbg=1)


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
    b.declare('p0', 'len', 'i', 'ins', 'bound')
    G, S = b.get, b.set
    S('bound', b.add(G('p0'), WIN))
    with b.if_(b.lt(G('len'), G('bound'))):
        S('bound', G('len'))
    S('i', G('p0'))
    S('ins', 0)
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
def build_patch():
    b = B2(20, 'pt')
    b.declare('delta', 'nrec', 'i', 'lim')
    G, S = b.get, b.set
    S('i', 0)
    with b.block('OB'):
        with b.loop('OL', proof=50):
            b.brif(b.mnot(b.lt(G('i'), G('nrec'))), 'OB')
            S('lim', b.add(G('i'), 900000))
            with b.block('VB'):
                with b.loop('VL', proof=51):
                    b.brif(b.mnot(b.lt(G('i'), G('lim'))), 'VB')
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
    S('Ns', b.callN(21, G('L'), G('kcs'), w))
    S('Ne', b.callN(21, G('L'), G('kcs'), w + 1))
    S('last', b.cast(b.eq(b.add(w, 1), G('K'))))
    # copy window
    eb = b.add(b.add(G('Ne'), WIN), 64)
    S('Eb', eb)
    with b.if_(b.mor(b.eq(G('last'), 1), b.lt(G('L'), G('Eb')))):
        S('Eb', G('L'))
    aw = b.shr(G('Ns'), 3)
    cnt = b.sub(b.add(b.shr(G('Eb'), 3), 1), aw)
    nw = b.add(b.shr(G('L'), 3), 2)
    S('nwv', nw)
    if o['thp'] == 1:
        with b.if_(b.lt(G('nwv'), THPW)):
            S('nwv', THPW)
    nwv = G('nwv')
    tw = b.shl(b.add(b.add(R0, b.sub(G('Eb'), G('Ns'))), 64), 1)
    b.emit('r0', 'RegionNew', 'i64x1', a=0, b=nwv)
    b.emit('r1', 'RegionNew', 'i64x1', a=1, b=b.k(STKW))
    S('twv', tw)
    if o['thp']:
        with b.if_(b.lt(G('twv'), THPW)):
            S('twv', THPW)
        S('twv', b.band(b.add(G('twv'), 262143), -262144))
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
    if o.get('gate'):
        if o.get('gate') == 2:
            send(b, done, 1)
        spin_recv(b, ctl)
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
    S('spos', b.callN(19, G('Ns'), G('L')))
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
    if o.get('hand'):
        b.emit('cs0', 'ChanSend', 'i64x1', a=rc, b=0)
    else:
        b.emit('d0', 'RegionDrop', 'i64x1', a=0, b=0)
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


# ---------------------------------------------------------------- func 26 entry
def build_entry(o):
    b = B2(26, 'en')
    b.declare('lenx', 'srca', 'tapa', 'L', 'cs', 'K', 'kcs', 'h1', 'h2', 'h3', 'r0', 'res', 'w', 'e', 'bw', 'np', 'sg', 'ok')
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
    b.emit('rn', 'RegionNew', 'i64x1', a=5, b=b.k(2048))
    if o.get('stage', 99) == 0:
        b.emit('rd', 'RegionDrop', 'i64x1', a=5, b=0)
        b.ret(0)
    # spawn
    for w in (1, 2, 3):
        with b.if_(b.lt(w, G('K'))):
            packed = b.bor(b.bor(b.bor(L, w << 24), b.shl(G('K'), 28)), b.shl(G('cs'), 32))
            tp_, sa_ = G('tapa'), G('srca')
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
    if o.get('gate') == 2:
        for w in (1, 2, 3):
            with b.if_(b.lt(w, G('K'))):
                spin_recv(b, 2 * (w - 1) + 1)
    if o.get('gate'):
        for w in (1, 2, 3):
            with b.if_(b.lt(w, G('K'))):
                send(b, 2 * (w - 1), 1)
    if o['prof']:
        b.store(1, 1900, clk(b))
    stage(1)
    n1 = b.callN(21, L, G('kcs'), 1)
    S('r0', b.callN(17, L, n1, 0))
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
    with b.if_(b.mnot(b.lt(G('res'), 0))):
        S('res', b.callN(25, 99, L))
    if o['prof']:
        b.store(1, 1903, clk(b))
    # wait for the copy-out of every released worker
    for w in (1, 2, 3):
        with b.if_(b.mnot(b.eq(b.band(G('np'), 1 << w), 0))):
            spin_recv(b, 2 * (w - 1) + 1)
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
    base = open('../core2/cap_core2.rls').read()
    lines = base.split('\n')
    out = []
    funcs = [build(dict(OPT, probes=o.get('probes', 0)), frag=True, fid=17, pre='f'), build_fexport(), build_prescan(), build_patch(), build_nb(o)]
    funcs += [build_worker(w, o) for w in (1, 2, 3)]
    funcs += [build_stitch(), build_entry(o), build_dbg()]
    ftxt = '\n'.join(f.text(f'# func {f.fid}: generated by research/par/mkpar.py') for f in funcs)
    sigs = {27: 3, 17: 3, 18: 4, 19: 2, 20: 2, 21: 3, 22: 3, 23: 3, 24: 3, 25: 2, 26: 3}
    pn = 100
    extra = []
    extra.append('ffi 0 lib="libc.so.6" sym="memcpy" params=ptr_mut,i64,i64 ret=i64 worker_safe=true')
    extra.append('ffi 1 lib="libc.so.6" sym="memmove" params=i64,ptr_mut,i64 ret=i64 worker_safe=true')
    extra.append('ffi 2 lib="libc.so.6" sym="madvise" params=ptr_mut,i64,i64 ret=i64 worker_safe=true')
    chans = [f'chan {c} cap=4 kind=i64' for c in range(6)]
    if o.get('hand'):
        chans += [f'chan {6 + c} cap=4 kind=region:i64 max=33554432' for c in range(3)]
    extra.append('export region par.scr 5')
    if o.get('hand'):
        extra.append('export region par.rcv 6')
    extra.append('export func cap::parse_par 26')
    extra.append('c_export 3 func=26 sym="cap_parse_par" params=buf_ro(0),buf_mut(1),buf_mut(2),i64,i64,i64 ret=i64')
    prf = []
    extra.append('c_export 4 func=27 sym="frag_dbg" params=buf_ro(0),buf_mut(1),buf_mut(2),i64,i64,i64 ret=i64')
    prf.append(f'proof {pn} rule=region_decl target=5 lo=0 hi=1048576 witness=i64:plain'); pn += 1
    if o.get('hand'):
        prf.append(f'proof {pn} rule=region_decl target=6 lo=0 hi=33554432 witness=i64:plain'); pn += 1
    for f, n in sigs.items():
        prf.append(f'proof {pn} rule=func_sig target={f} lo={n} hi={",".join(["i64"] * n)} witness=i64'); pn += 1
    eff = {17: [(0, 'leased'), (1, 'owned'), (2, 'owned')], 18: [(1, 'owned'), (2, 'owned')], 19: [(0, 'leased')],
           20: [(2, 'owned')], 21: [], 22: [(0, 'moved'), (1, 'moved'), (2, 'moved')], 23: [(0, 'moved'), (1, 'moved'), (2, 'moved')],
           24: [(0, 'moved'), (1, 'moved'), (2, 'moved')], 25: [(2, 'owned'), (5, 'owned')],
           26: [(0, 'leased'), (1, 'owned'), (2, 'owned'), (5, 'moved')] + ([(6, 'moved')] if o.get('hand') else []), 27: [(0, 'leased'), (1, 'owned'), (2, 'owned')]}
    for f, lst in eff.items():
        if not lst:
            prf.append(f'proof {pn} rule=func_region_effect func={f} slot=none pre=owned post=owned'); pn += 1
        for s, st in lst:
            prf.append(f'proof {pn} rule=func_region_effect func={f} slot={s} pre={st} post={st}'); pn += 1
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
