"""Tiny builder for Rul .rls text (flat SSA graph).  Used by all stage-1 variants."""
import itertools

U64 = (1 << 64) - 1
def s64(v):
    v &= U64
    return v - (1 << 64) if v >> 63 else v

class Fn:
    def __init__(self, fid, nargs=1):
        self.fid = fid; self.nargs = nargs
        self.consts = {}; self.cl = []; self.body = []; self.n = 0
    def name(self, p="v"):
        self.n += 1; return f"${p}{self.n}"
    def c(self, v):
        v = s64(v)
        if v not in self.consts:
            nm = f"$k{len(self.consts)}"
            self.consts[v] = nm
            self.cl.append(f"node {nm} = ConstI64 i64x1 const_i64={v}")
        return self.consts[v]
    constmode = "imm"      # imm | local : how big 64-bit constants are materialised
    def kl(self, v):
        """loop-invariant constant: as ConstI64 (imm) or as SSA LocalGet defined in the prologue"""
        v = s64(v)
        if self.constmode == "imm" or -2**31 <= v < 2**31:
            return self.c(v)
        key = ("L", v)
        if key not in self.consts:
            slot = 20 + len([k for k in self.consts if isinstance(k, tuple)])
            kc = self.c(v)
            nm = f"$kl{slot}"
            self.consts[key] = nm
            self.cl.append(f"node $kls{slot} = LocalSet i64x1 a={slot} b={kc}")
            self.cl.append(f"node {nm} = LocalGet i64x1 a={slot} b=0")
        return self.consts[key]
    def _o(self, x):
        if isinstance(x, int):
            return self.kl(x)
        return x
    def emit(self, op, lane="i64x1", a=0, b=0, extra="", dest=True, c=None):
        nm = self.name()
        s = f"node {nm} = {op} {lane}{(' ' + extra) if extra else ''} a={a} b={b}"
        if c is not None: s += f" c={c}"
        self.body.append(s)
        return nm
    # ALU
    def bin(self, op, a, b): return self.emit(op, "i64x1", self._o(a), self._o(b))
    def add(self, a, b): return self.bin("Add", a, b)
    def sub(self, a, b): return self.bin("Sub", a, b)
    def mul(self, a, b): return self.bin("Mul", a, b)
    def and_(self, a, b): return self.bin("BitAnd", a, b)
    def or_(self, a, b): return self.bin("BitOr", a, b)
    def xor(self, a, b): return self.bin("BitXor", a, b)
    def shl(self, a, b): return self.bin("Shl", a, b)
    def shr(self, a, b): return self.bin("ShrU", a, b)
    def sar(self, a, b): return self.bin("ShrS", a, b)
    def not_(self, a): return self.xor(a, -1)
    def neg(self, a): return self.sub(0, a)
    def cmp(self, op, a, b): return self.emit(op, "maskx1", self._o(a), self._o(b))
    def lt(self, a, b): return self.cmp("CmpLt", a, b)
    def eq(self, a, b): return self.cmp("CmpEq", a, b)
    def mnot(self, m): return self.emit("MaskNot", "maskx1", m, 0)
    def mand(self, a, b): return self.emit("MaskAnd", "maskx1", a, b)
    def mor(self, a, b): return self.emit("MaskOr", "maskx1", a, b)
    def cast(self, m): return self.emit("Cast", "i64x1", m, 0)
    def get(self, slot): return self.emit("LocalGet", "i64x1", slot, 0)
    def set(self, slot, v): return self.emit("LocalSet", "i64x1", slot, self._o(v))
    def load(self, region, idx, proof=None):
        return self.emit("RegionLoad", "i64x1", region, idx, extra=(f"proof={proof}" if proof else ""))
    def store(self, region, idx, val, proof=None):
        return self.emit("RegionStore", "i64x1", region, idx, c=val, extra=(f"proof={proof}" if proof else ""))
    def cdl(self, seg, off, lane="i64x1"):
        return self.emit("ConstDataLoad", lane, seg, off)
    def rlen(self, region): return self.emit("RegionLen", "i64x1", region, 0)
    def block(self): return self.emit("Block", "i64x1", 0, 0)
    def loop(self, proof): return self.emit("Loop", "i64x1", 0, 0, extra=f"proof={proof}")
    def if_(self, m): return self.emit("If", "i64x1", m, 0)
    def else_(self): return self.emit("Else", "i64x1", 0, 0)
    def end(self, a=0, b=0): return self.emit("End", "i64x1", a, b)
    def br(self, d): return self.emit("Br", "i64x1", d, 0)
    def brif(self, m, d): return self.emit("BrIf", "i64x1", m, d)
    def ret(self, v): return self.emit("Return", "i64x1", v, 0)
    def call(self, fid, *args):
        args=[self._o(x) if isinstance(x,int) else x for x in args]
        if len(args)>2:
            self.body.append(f"node {self.name()} = CallArg i64x1 a={args[2]} b={args[3] if len(args)>3 else 'none'}")
        nm=self.name()
        self.body.append(f"node {nm} = Call i64x1 a={fid} b={args[0] if args else 'none'} c={args[1] if len(args)>1 else 'none'}")
        return nm
    def render(self):
        out = [f"node $fn_{self.fid} = Func i64x1 a={self.fid} b=0"]
        out += self.cl + self.body
        return out

def header(regions, funcs, cexport, loopbound=1000000, extra_proofs=(), data=()):
    """regions: list of (slot, elemtype, maxlen).  funcs: list of (fid, arity, [(slot, pre)])"""
    L = ["cap NONE", ""]
    for (sym, fid, params) in cexport:
        pass
    return L

def module(funcs, entry, data=(), sym="s1_index", nregion_slots=3, region_hi=33554432, loop_hi=1000000, effects=None, extra=""):
    """funcs: list of Fn ordered by fid (callee id < caller id).  entry: fid exported.
    effects: {fid: [(slot, pre, post)]}"""
    L = ["cap NONE", "",
         "export region s1.src 0", "export region s1.stack 1", "export region s1.out 2",
         f"export func s1::index {entry}",
         f'c_export 0 func={entry} sym="{sym}" params=buf_ro(0),buf_mut(1),buf_mut(2),i64 ret=i64', ""]
    pid = 0
    def P(s):
        nonlocal pid
        pid += 1; L.append(f"proof {pid} {s}"); return pid
    for slot in range(3):
        P(f"rule=region_decl target={slot} lo=0 hi={region_hi} witness=i64:plain")
    for f in funcs:
        P(f"rule=func_sig target={f.fid} lo={f.nargs} hi={','.join(['i64']*f.nargs) if f.nargs else '0'} witness=i64")
    effects = effects or {}
    for f in funcs:
        for (slot, pre) in effects.get(f.fid, [(0, "leased"), (1, "owned"), (2, "owned")] if f.fid == entry else []):
            P(f"rule=func_region_effect func={f.fid} slot={slot} pre={pre} post={pre}")
    lb = P(f"rule=loop_bound target=0 lo=0 hi={loop_hi} witness=0")
    L.append(extra)
    for i, h in enumerate(data):
        L.append(f'data seg {i} hex "{h}"')
    L.append("")
    for f in funcs:
        L += f.render()
        L.append("")
    L.append(f"output $fn_{entry}")
    return "\n".join(L).replace("PROOF_LB", str(lb)) + "\n", lb
