#!/usr/bin/env python3
# t4.rls: copy-in / copy-out cost. worker(addr_in, nwords, addr_out): RegionNew, memcpy in (libc via worker_safe FFI),
# [optional touch pass], memcpy out to caller memory. t_copyN(in, out, nbytes).
o=[]; w=o.append
w("cap TASK|DIVERGE|FFI")
w('ffi 0 lib="libc.so.6" sym="memcpy" params=ptr_mut,i64,i64 ret=i64 worker_safe=true')
w('ffi 1 lib="libc.so.6" sym="memmove" params=i64,ptr_mut,i64 ret=i64 worker_safe=true')
w("proof 1 rule=region_decl target=0 lo=0 hi=33554432 witness=i64:plain")
w("proof 2 rule=func_sig target=0 lo=3 hi=i64,i64,i64 witness=i64")
w("proof 20 rule=func_region_effect func=0 slot=0 pre=moved post=moved")
for n in (1,2,3,4):
    w(f"export func t4::copy{n} {n}")
    w(f'c_export {n-1} func={n} sym="t_copy{n}" params=i64,i64,i64 ret=i64')
    w(f"proof {2+n} rule=func_sig target={n} lo=3 hi=i64,i64,i64 witness=i64")
    w(f"proof {20+n} rule=func_region_effect func={n} slot=none pre=owned post=owned")
w("""
node $f0 = Func i64x1 a=0 b=0
node $ain = LocalGet i64x1 a=0 b=0
node $nw = LocalGet i64x1 a=1 b=0
node $aout = LocalGet i64x1 a=2 b=0
node $z = ConstI64 i64x1 const_i64=0
node $k3 = ConstI64 i64x1 const_i64=3
node $nb = Shl i64x1 a=$nw b=$k3
node $rn = RegionNew i64x1 a=0 b=$nw
node $fb = FfiBuf i64x1 a=0 b=ptr_mut c=$z d=$nw
node $mc = FfiCall i64x1 a=0 b=$fb c=$ain d=$nb
node $fb2 = FfiBuf i64x1 a=0 b=ptr_mut c=$z d=$nw
node $mc2 = FfiCall i64x1 a=1 b=$aout c=$fb2 d=$nb
node $dr = RegionDrop i64x1 a=0 b=0
node $e0 = End i64x1 a=$mc2 b=1
""")
for n in (1,2,3,4):
    w(f"""
node $F{n} = Func i64x1 a={n} b=0
node $A{n} = LocalGet i64x1 a=0 b=0
node $O{n} = LocalGet i64x1 a=1 b=0
node $B{n} = LocalGet i64x1 a=2 b=0
node $K3_{n} = ConstI64 i64x1 const_i64=3
node $Nn_{n} = ConstI64 i64x1 const_i64={n}
node $W{n} = ShrU i64x1 a=$B{n} b=$K3_{n}
node $C{n} = Div i64x1 a=$W{n} b=$Nn_{n}
node $CB{n} = Shl i64x1 a=$C{n} b=$K3_{n}""")
    for k in range(n):
        w(f"node $ko{n}_{k} = ConstI64 i64x1 const_i64={k}")
        w(f"node $off{n}_{k} = Mul i64x1 a=$CB{n} b=$ko{n}_{k}")
        w(f"node $ad{n}_{k} = Add i64x1 a=$A{n} b=$off{n}_{k}")
        w(f"node $od{n}_{k} = Add i64x1 a=$O{n} b=$off{n}_{k}")
        w(f"node $ca{n}_{k} = CallArg i64x1 a=$od{n}_{k} b=none")
        w(f"node $h{n}_{k} = TaskSpawn i64x1 a=0 b=$ad{n}_{k} c=$C{n}")
    w(f"node $s{n}_acc = ConstI64 i64x1 const_i64=0")
    prev=f"s{n}_acc"
    for k in range(n):
        w(f"node $j{n}_{k} = TaskJoin i64x1 a=$h{n}_{k} b=0")
        w(f"node $x{n}_{k} = Add i64x1 a=${prev} b=$j{n}_{k}")
        prev=f"x{n}_{k}"
    w(f"node $E{n} = End i64x1 a=${prev} b=1")
print("\n".join(o))
