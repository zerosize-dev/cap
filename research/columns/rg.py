# Tiny node-text emitter helper for Rul .rls IR (research/columns).
class F:
    def __init__(self, fid, ret="i64x1", nargs=1):
        self.fid, self.rett, self.n, self.lines, self.consts = fid, ret, 0, [], {}
        self.nargs = nargs
        self.p = f"f{fid}"
        self.head = f"node $fn_{fid} = Func {ret} a={fid} b=0"
        self.pre = []
    def nm(self):
        self.n += 1
        return f"{self.p}_{self.n}"
    def emit_raw(self, s): self.lines.append(s)
    def op(self, opc, lane="i64x1", extra="", **kw):
        name = self.nm()
        a = " ".join(f"{k}={v}" for k, v in kw.items())
        self.lines.append(f"node ${name} = {opc} {lane} {extra} {a}".replace("  ", " "))
        return "$" + name
    def c(self, v):
        v = sgn(v & ((1 << 64) - 1))
        if v not in self.consts:
            name = self.nm()
            self.pre.append(f"node ${name} = ConstI64 i64x1 const_i64={v}")
            self.consts[v] = "$" + name
        return self.consts[v]
    def cf(self, v, lane="f64x4"):
        k = (v, lane)
        if k not in self.consts:
            name = self.nm()
            self.pre.append(f"node ${name} = ConstF64 {lane} const={v}")
            self.consts[k] = "$" + name
        return self.consts[k]
    # i64 ops
    def add(s, a, b): return s.op("Add", a=a, b=b)
    def sub(s, a, b): return s.op("Sub", a=a, b=b)
    def mul(s, a, b): return s.op("Mul", a=a, b=b)
    def band(s, a, b): return s.op("BitAnd", a=a, b=b)
    def bor(s, a, b): return s.op("BitOr", a=a, b=b)
    def bxor(s, a, b): return s.op("BitXor", a=a, b=b)
    def shl(s, a, b): return s.op("Shl", a=a, b=b)
    def shr(s, a, b): return s.op("ShrU", a=a, b=b)
    def lget(s, i): return s.op("LocalGet", a=i, b=0)
    def lset(s, i, v): return s.op("LocalSet", a=i, b=v)
    def rload(s, slot, idx, lane="i64x1"): return s.op("RegionLoad", lane, a=slot, b=idx)
    def rstore(s, slot, idx, v, lane="i64x1"): return s.op("RegionStore", lane, a=slot, b=idx, c=v)
    def cmplt(s, a, b): return s.op("CmpLt", "maskx1", a=a, b=b)
    def cmpeq(s, a, b): return s.op("CmpEq", "maskx1", a=a, b=b)
    def mnot(s, a): return s.op("MaskNot", "maskx1", a=a, b=0)
    def brif(s, m, d): return s.op("BrIf", a=m, b=d)
    def br(s, d): return s.op("Br", a=d, b=0)
    def end(s, a=0, b=0): return s.op("End", a=a, b=b)
    def block(s): return s.op("Block", a=0, b=0)
    def loop(s, proof): return s.op("Loop", extra=f"proof={proof}", a=0, b=0)
    def if_(s, m): return s.op("If", a=m, b=0)
    def ret(s, v): return s.op("Return", a=v, b=0)
    def text(self): return "\n".join([self.head] + self.pre + self.lines)

def eqhi(f, w, pat):
    """exact byte-equality: 0x80 in each byte lane of w equal to pat byte (pat is the replicated constant)."""
    x = f.bxor(w, f.c(pat))
    y = f.add(f.band(x, f.c(0x7F7F7F7F7F7F7F7F)), f.c(0x7F7F7F7F7F7F7F7F))
    nz = f.band(f.bor(y, x), f.c(-0x7F7F7F7F7F7F7F80))  # 0x8080808080808080 as signed
    return f.bxor(nz, f.c(-0x7F7F7F7F7F7F7F80))

def rep(b): return b * 0x0101010101010101
def sgn(v): return v - (1 << 64) if v >= (1 << 63) else v

def movemask8(f, hi):
    """hi has 0x80 bits per byte -> 8-bit mask (bit j = byte j)."""
    t = f.shr(hi, f.c(7))
    m = f.mul(t, f.c(0x0102040810204080))
    return f.shr(m, f.c(56))

LOOP_HDR = """proof 90 rule=loop_bound target=0 lo=0 hi=64 witness=0
proof 91 rule=loop_bound target=0 lo=0 hi=1000000 witness=0"""
