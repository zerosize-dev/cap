#!/usr/bin/env python3
# Column-kernel microbenchmarks.  Each kernel: regions slot0 f64 in (buf_ro), slot1 f64 out (buf_mut), arg n = #lanes.
from rg import LOOP_HDR
HDR = """cap NONE
export region k.in 0
export region k.out 1
{exports}
{cexports}
proof 1 rule=region_decl target=0 lo=0 hi=33554432 witness=f64:plain
proof 2 rule=region_decl target=1 lo=0 hi=33554432 witness=f64:plain
{sigs}"""
def kern(fid, body_lines, ret_nodes=None, store=True):
    L = [f"node $fn_{fid} = Func f64x1 fg=0 pol=l1 proof=0 tok=pure a={fid} b=0",
         "node $n = LocalGet i64x1 fg=0 pol=l1 proof=0 tok=pure a=0 b=0"]
    L += [("node " + l) if not l.startswith("node") else l for l in body_lines]
    L += ["node $ret = Return f64x1 fg=0 pol=l1 proof=0 tok=pure a=$res b=0",
          "node $end = End i64x1 fg=0 pol=l1 proof=0 tok=pure a=0 b=0"]
    return L
def N(name, op, lane, **kw):
    a = " ".join(f"{k}={v}" for k, v in kw.items())
    return f"${name} = {op} {lane} fg=1 pol=simd proof=0 tok=pure {a}"
def build(kernels, path):
    ex = "\n".join(f"export func k::{n} {i}" for i, (n, _) in enumerate(kernels))
    cx = "\n".join(f'c_export {i} func={i} sym="k_{n}" params=buf_ro(0),buf_mut(1),i64 ret=f64' for i, (n, _) in enumerate(kernels))
    sg = []; k = 3
    for i in range(len(kernels)):
        sg.append(f"proof {k} rule=func_sig target={i} lo=1 hi=i64 witness=f64"); k += 1
        sg.append(f"proof {k} rule=func_region_effect func={i} slot=0 pre=leased post=leased"); k += 1
        sg.append(f"proof {k} rule=func_region_effect func={i} slot=1 pre=owned post=owned"); k += 1
    txt = HDR.format(exports=ex, cexports=cx, sigs="\n".join(sg)) + "\n"
    for i, (n, body) in enumerate(kernels):
        # rename per-function node names to be unique
        txt += "\n".join(l.replace("$", f"$f{i}_") if l.startswith("node") else l for l in kern(i, body)).replace(f"$f{i}_fn_{i}", f"$fn_{i}") + "\n"
    txt += f"output $fn_{len(kernels)-1}\n"
    open(path, "w").write(txt)

def c(name, v, lane="f64x4"): return f"${name} = ConstF64 {lane} const={v}"
K = []
# k0: load+store copy
K.append(("copy", [N("x","RegionColumn","f64x4",a=0,b="$n"), N("st","RegionColumnStore","f64x4",a=1,b="$n",c="$x"), c("res",0.0,"f64x1")]))
# k1: cmpeq const -> SelectZero(1.0) -> store
K.append(("cmp1", [N("x","RegionColumn","f64x4",a=0,b="$n"), c("q",34.0), c("one",1.0),
   N("m","CmpEq","maskx4",a="$x",b="$q"), N("s","SelectZero","f64x4",a="$m",b="$one"),
   N("st","RegionColumnStore","f64x4",a=1,b="$n",c="$s"), c("res",0.0,"f64x1")]))
# k2: 6 compares OR'd (structural-like) -> store
def multi(nc):
    L = [N("x","RegionColumn","f64x4",a=0,b="$n"), c("one",1.0)]
    for i in range(nc):
        L.append(c(f"c{i}", 30.0+i)); L.append(N(f"m{i}","CmpEq","maskx4",a="$x",b=f"$c{i}"))
    acc="$m0"
    for i in range(1,nc):
        L.append(N(f"o{i}","MaskOr","maskx4",a=acc,b=f"$m{i}")); acc=f"$o{i}"
    L += [N("s","SelectZero","f64x4",a=acc,b="$one"), N("st","RegionColumnStore","f64x4",a=1,b="$n",c="$s"), c("res",0.0,"f64x1")]
    return L
K.append(("cmp6", multi(6)))
K.append(("cmp10", multi(10)))
# k4: cmp1 + ReduceSum (count)
K.append(("cnt1", [N("x","RegionColumn","f64x4",a=0,b="$n"), c("q",34.0), c("one",1.0),
   N("m","CmpEq","maskx4",a="$x",b="$q"), N("s","SelectZero","f64x4",a="$m",b="$one"),
   N("res","ReduceSum","f64x1",a="$s",b=0)]))
K.append(("addden", [N("x","RegionColumn","f64x4",a=0,b="$n"), N("y","Add","f64x4",a="$x",b="$x"), N("st","RegionColumnStore","f64x4",a=1,b="$n",c="$y"), c("res",0.0,"f64x1")]))
K.append(("mulden", [N("x","RegionColumn","f64x4",a=0,b="$n"), c("k",3.2733906078961419e150), N("y","Mul","f64x4",a="$x",b="$k"), N("st","RegionColumnStore","f64x4",a=1,b="$n",c="$y"), c("res",0.0,"f64x1")]))
K.append(("minden", [N("x","RegionColumn","f64x4",a=0,b="$n"), c("k",1e-310), N("y","Min","f64x4",a="$x",b="$k"), N("st","RegionColumnStore","f64x4",a=1,b="$n",c="$y"), c("res",0.0,"f64x1")]))
if __name__ == "__main__":
    build(K, "col.rls")
# --- FilterCompact tests (appended)
FC = []
# fc_store REJECTED by verifier: ShapeMismatch RegionCol vs CompactedRegionCol (cannot store a compacted column)
FC.append(("fc_sum", [N("x","RegionColumn","f64x4",a=0,b="$n"), c("q",5.0),
   N("m","CmpGt","maskx4",a="$x",b="$q"), N("f","FilterCompact","f64x4",a="$m",b="$x"),
   N("res","ReduceSum","f64x1",a="$f",b=0)]))
FC.append(("fc_big", [N("x","RegionColumn","f64x4",a=0,b="$n"), c("q",34.0),
   N("m","CmpEq","maskx4",a="$x",b="$q"), N("f","FilterCompact","f64x4",a="$m",b="$x"),
   N("res","ReduceSum","f64x1",a="$f",b=0)]))
if __name__ == "__main__":
    build(FC, "colfc.rls")
