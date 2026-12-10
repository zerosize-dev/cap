# Tiny SSA builder for the Rul node text format (dev tool; deliverable is the generated .rls).
import contextlib

H = -9187201950435737472      # 0x8080808080808080
M = 9187201950435737471       # 0x7f7f7f7f7f7f7f7f
S20 = 2314885530818453536     # 0x2020...
Q22 = 2459565876494606882     # 0x2222...
B5C = 6655295901103053916     # 0x5c5c...
C60 = 0x6060606060606060
IX = 283686952306183          # 0x0001020304050607


class B:
    def __init__(self, fid, prefix='x'):
        self.fid = fid
        self.pre = prefix
        self.n = 0
        self.body = []
        self.consts = {}
        self.cl = []
        self.scopes = []      # list of label names (None for anonymous)
        self.locs = {}

    def _nm(self, base):
        self.n += 1
        return f'${self.pre}{self.n}_{base}'

    def emit(self, base, op, lane='i64x1', **kw):
        nm = self._nm(base)
        extra = ''.join(f' {k}={v}' for k, v in kw.items())
        self.body.append(f'node {nm} = {op} {lane}{extra}')
        return nm

    def k(self, v):
        if isinstance(v, str):
            return v
        if v >= (1 << 63):
            v -= (1 << 64)
        if v not in self.consts:
            nm = f'${self.pre}k{len(self.consts)}'
            self.consts[v] = nm
            self.cl.append(f'node {nm} = ConstI64 i64x1 const_i64={v}')
        return self.consts[v]

    def fk(self, v):
        key = ('f', v)
        if key not in self.consts:
            nm = f'${self.pre}kf{len(self.consts)}'
            self.consts[key] = nm
            self.cl.append(f'node {nm} = ConstF64 f64x1 const={v!r}')
        return self.consts[key]

    def fop(self, op, a, b, c=None):
        if c is None:
            return self.emit(op.lower(), op, 'f64x1', a=a, b=b)
        return self.emit(op.lower(), op, 'f64x1', a=a, b=b, c=c)

    def fcast(self, a): return self.emit('fcast', 'Cast', 'f64x1', a=a, b=0)
    def icast(self, a): return self.emit('icast', 'Cast', 'i64x1', a=a, b=0)

    def _a(self, x):
        return self.k(x) if isinstance(x, int) else x

    def _bin(self, op, a, b, lane='i64x1'):
        return self.emit(op.lower(), op, lane, a=self._a(a), b=self._a(b))

    def add(self, a, b): return self._bin('Add', a, b)
    def sub(self, a, b): return self._bin('Sub', a, b)
    def mul(self, a, b): return self._bin('Mul', a, b)
    def band(self, a, b): return self._bin('BitAnd', a, b)
    def bor(self, a, b): return self._bin('BitOr', a, b)
    def bxor(self, a, b): return self._bin('BitXor', a, b)
    def shl(self, a, b): return self._bin('Shl', a, b)
    def shr(self, a, b): return self._bin('ShrU', a, b)
    def eq(self, a, b): return self._bin('CmpEq', a, b, 'maskx1')
    def lt(self, a, b): return self._bin('CmpLt', a, b, 'maskx1')
    def gt(self, a, b): return self._bin('CmpGt', a, b, 'maskx1')
    def ltu(self, a, b): return self._bin('CmpLtU', a, b, 'maskx1')
    def mnot(self, m): return self.emit('mnot', 'MaskNot', 'maskx1', a=m, b=0)
    def mand(self, a, b): return self._bin('MaskAnd', a, b, 'maskx1')
    def mor(self, a, b): return self._bin('MaskOr', a, b, 'maskx1')
    def cast(self, m): return self.emit('cast', 'Cast', 'i64x1', a=m, b=0)
    def neg(self, a): return self.sub(0, a)
    def bnot(self, a): return self.bxor(a, -1)

    def load(self, slot, idx): return self.emit('ld', 'RegionLoad', 'i64x1', a=slot, b=self._a(idx))
    def store(self, slot, idx, val): return self.emit('st', 'RegionStore', 'i64x1', a=slot, b=self._a(idx), c=self._a(val))
    def rlen(self, slot): return self.emit('len', 'RegionLen', 'i64x1', a=slot, b=0)

    def call(self, fid, a=None, b=None):
        a = self._a(a) if a is not None else 'none'
        b = self._a(b) if b is not None else 'none'
        return self.emit('call', 'Call', 'i64x1', a=fid, b=a, c=b)

    def declare(self, *names):
        for n in names:
            self.locs[n] = len(self.locs)

    def get(self, name): return self.emit('g_' + name, 'LocalGet', 'i64x1', a=self.locs[name], b=0)
    def set(self, name, v): return self.emit('s_' + name, 'LocalSet', 'i64x1', a=self.locs[name], b=self._a(v))

    @contextlib.contextmanager
    def block(self, label=None):
        self.emit('block', 'Block', 'i64x1', a=0, b=0)
        self.scopes.append(label)
        try:
            yield
        finally:
            self.scopes.pop()
            self.emit('end', 'End', 'i64x1', a=0, b=0)

    @contextlib.contextmanager
    def loop(self, label=None, proof=51):
        self.emit('loop', 'Loop', 'i64x1', proof=proof, a=0, b=0)
        self.scopes.append(label)
        try:
            yield
        finally:
            self.scopes.pop()
            self.emit('end', 'End', 'i64x1', a=0, b=0)

    @contextlib.contextmanager
    def if_(self, mask):
        self.emit('if', 'If', 'i64x1', a=mask, b=0)
        self.scopes.append(None)
        try:
            yield
        finally:
            self.scopes.pop()
            self.emit('end', 'End', 'i64x1', a=0, b=0)

    def else_(self):
        self.emit('else', 'Else', 'i64x1', a=0, b=0)

    def depth(self, label):
        for i, l in enumerate(reversed(self.scopes)):
            if l == label:
                return i
        raise KeyError(label)

    def br(self, label): return self.emit('br', 'Br', 'i64x1', a=self.depth(label), b=0)
    def brif(self, mask, label): return self.emit('brif', 'BrIf', 'i64x1', a=mask, b=self.depth(label))
    def ret(self, v): return self.emit('ret', 'Return', 'i64x1', a=self._a(v), b=0)

    def if_eq(self, a, b): return self.if_(self.eq(a, b))
    def if_lt(self, a, b): return self.if_(self.lt(a, b))
    def if_ltu(self, a, b): return self.if_(self.ltu(a, b))
    def if_gt(self, a, b): return self.if_(self.gt(a, b))
    def if_ne(self, a, b): return self.if_(self.mnot(self.eq(a, b)))
    def if_ge(self, a, b): return self.if_(self.mnot(self.lt(a, b)))
    def if_nz(self, a): return self.if_(self.mnot(self.eq(a, 0)))
    def if_z(self, a): return self.if_(self.eq(a, 0))

    def text(self, header=''):
        out = [header] if header else []
        out.append(f'node $fn_{self.fid} = Func i64x1 a={self.fid} b=0')
        out += self.cl
        out += self.body
        return '\n'.join(out) + '\n'

    def finish(self, retval):
        self.emit('fend', 'End', 'i64x1', a=self._a(retval), b=1)
