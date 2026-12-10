#!/usr/bin/env python3
# par_full.rls = cap.rls + N workers that EACH copy the whole input (libc memcpy via worker_safe FFI from a raw
# address passed as i64) into a worker-local region and run the unmodified cap::parse on it.
# Purpose: measure real parse-kernel multi-core scaling + worker overhead (copy-in, tape page faults, spawn/join).
import re,sys
src=open('../../src/cap.rls').read().split('\n')
out=[]
for l in src:
    if l.startswith('cap NONE'): l='cap TASK|DIVERGE|FFI'
    if l.startswith('output $fn_12'):
        out.append('@@FUNCS@@')
    out.append(l)
    if l.startswith('c_export 2'):
        out.append('ffi 0 lib="libc.so.6" sym="memcpy" params=ptr_mut,i64,i64 ret=i64 worker_safe=true')
        for n in (1,2,3,4):
            out.append(f'export func cap::par{n} {17+n}')
            out.append(f'c_export {2+n} func={17+n} sym="par_full{n}" params=i64,i64 ret=i64')
    if l.startswith('proof 51 '):
        out.append('proof 60 rule=func_sig target=17 lo=2 hi=i64,i64 witness=i64')
        out.append('proof 61 rule=func_region_effect func=17 slot=0 pre=moved post=moved')
        out.append('proof 62 rule=func_region_effect func=17 slot=1 pre=moved post=moved')
        out.append('proof 63 rule=func_region_effect func=17 slot=2 pre=moved post=moved')
        for n in (1,2,3,4):
            out.append(f'proof {70+n} rule=func_sig target={17+n} lo=2 hi=i64,i64 witness=i64')
            out.append(f'proof {80+n} rule=func_region_effect func={17+n} slot=none pre=owned post=owned')
f=[]
w=f.append
w("""
node $fn_17 = Func i64x1 a=17 b=0
node $w_addr = LocalGet i64x1 a=0 b=0
node $w_len = LocalGet i64x1 a=1 b=0
node $w_k0 = ConstI64 i64x1 const_i64=0
node $w_k2 = ConstI64 i64x1 const_i64=2
node $w_k3 = ConstI64 i64x1 const_i64=3
node $w_k2048 = ConstI64 i64x1 const_i64=2048
node $w_nw0 = ShrU i64x1 a=$w_len b=$w_k3
node $w_nw = Add i64x1 a=$w_nw0 b=$w_k2
node $w_tw0 = Shl i64x1 a=$w_len b=$w_k2
node $w_tw = Add i64x1 a=$w_tw0 b=$w_k2
node $w_r0 = RegionNew i64x1 a=0 b=$w_nw
node $w_r1 = RegionNew i64x1 a=1 b=$w_k2048
node $w_r2 = RegionNew i64x1 a=2 b=$w_tw
node $w_fb = FfiBuf i64x1 a=0 b=ptr_mut c=$w_k0 d=$w_nw
node $w_mc = FfiCall i64x1 a=0 b=$w_fb c=$w_addr d=$w_len
node $w_ls = RegionLease i64x1 a=0 b=0
node $w_p = Call i64x1 a=12 b=$w_len c=none
node $w_el = RegionEndLease i64x1 a=0 b=0
node $w_d0 = RegionDrop i64x1 a=0 b=0
node $w_d1 = RegionDrop i64x1 a=1 b=0
node $w_d2 = RegionDrop i64x1 a=2 b=0
node $w_end = End i64x1 a=$w_p b=1
""")
for n in (1,2,3,4):
    w(f"node $fn_{17+n} = Func i64x1 a={17+n} b=0")
    w(f"node $e{n}_a = LocalGet i64x1 a=0 b=0")
    w(f"node $e{n}_l = LocalGet i64x1 a=1 b=0")
    for k in range(n):
        w(f"node $e{n}_h{k} = TaskSpawn i64x1 a=17 b=$e{n}_a c=$e{n}_l")
    w(f"node $e{n}_s = ConstI64 i64x1 const_i64=0")
    prev=f"e{n}_s"
    for k in range(n):
        w(f"node $e{n}_j{k} = TaskJoin i64x1 a=$e{n}_h{k} b=0")
        w(f"node $e{n}_x{k} = Add i64x1 a=${prev} b=$e{n}_j{k}")
        prev=f"e{n}_x{k}"
    w(f"node $e{n}_end = End i64x1 a=${prev} b=1")
funcs='\n'.join(f)
print('\n'.join(out).replace('@@FUNCS@@',funcs))
