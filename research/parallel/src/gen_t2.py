#!/usr/bin/env python3
# Generates t2.rls: worker pool bandwidth test. worker(addr,nwords,passes): RegionNew+libc memcpy (FFI, worker_safe)
# from raw caller address, then XOR-scan `passes` times. t_scanN(addr,nbytes,passes) spawns N workers.
import sys
out = []
w = out.append
w("cap TASK|DIVERGE|FFI")
w("ffi 0 lib=\"libc.so.6\" sym=\"memcpy\" params=ptr_mut,i64,i64 ret=i64 worker_safe=true")
w("proof 1 rule=region_decl target=0 lo=0 hi=33554432 witness=i64:plain")
w("proof 2 rule=func_sig target=0 lo=3 hi=i64,i64,i64 witness=i64")
for n in (1,2,3,4):
    w(f"export func t2::scan{n} {n}")
    w(f"c_export {n-1} func={n} sym=\"t_scan{n}\" params=i64,i64,i64 ret=i64")
    w(f"proof {2+n} rule=func_sig target={n} lo=3 hi=i64,i64,i64 witness=i64")
w("proof 20 rule=func_region_effect func=0 slot=0 pre=moved post=moved")
for n in (1,2,3,4):
    w(f"proof {20+n} rule=func_region_effect func={n} slot=none pre=owned post=owned")
# worker
w("""
node $f0 = Func i64x1 a=0 b=0
node $addr = LocalGet i64x1 a=0 b=0
node $nw = LocalGet i64x1 a=1 b=0
node $ps = LocalGet i64x1 a=2 b=0
node $z = ConstI64 i64x1 const_i64=0
node $o = ConstI64 i64x1 const_i64=1
node $k3 = ConstI64 i64x1 const_i64=3
node $k4 = ConstI64 i64x1 const_i64=4
node $nb = Shl i64x1 a=$nw b=$k3
node $rn = RegionNew i64x1 a=0 b=$nw
node $fb = FfiBuf i64x1 a=0 b=ptr_mut c=$z d=$nw
node $mc = FfiCall i64x1 a=0 b=$fb c=$addr d=$nb
node $acc0 = LocalSet i64x1 a=3 b=$z
node $p0 = LocalSet i64x1 a=4 b=$z
node $bo = Block i64x1 a=0 b=0
node $lo = Loop i64x1 a=0 b=0
node $pi = LocalGet i64x1 a=4 b=0
node $pd = CmpEq maskx1 a=$pi b=$ps
node $pb = BrIf i64x1 a=$pd b=1
node $i0 = LocalSet i64x1 a=5 b=$z
node $bi = Block i64x1 a=0 b=0
node $li = Loop i64x1 a=0 b=0
node $ii = LocalGet i64x1 a=5 b=0
node $id = CmpEq maskx1 a=$ii b=$nw
node $ib = BrIf i64x1 a=$id b=1
node $v0 = RegionLoad i64x1 a=0 b=$ii
node $ca = LocalGet i64x1 a=3 b=0
node $x0 = BitXor i64x1 a=$ca b=$v0
node $sa = LocalSet i64x1 a=3 b=$x0
node $ni = Add i64x1 a=$ii b=$o
node $si = LocalSet i64x1 a=5 b=$ni
node $bki = Br i64x1 a=0 b=0
node $eli = End i64x1 a=0 b=0
node $ebi = End i64x1 a=0 b=0
node $np = Add i64x1 a=$pi b=$o
node $sp = LocalSet i64x1 a=4 b=$np
node $bko = Br i64x1 a=0 b=0
node $elo = End i64x1 a=0 b=0
node $ebo = End i64x1 a=0 b=0
node $dr = RegionDrop i64x1 a=0 b=0
node $rv = LocalGet i64x1 a=3 b=0
node $e0 = End i64x1 a=$rv b=1
""")
# exporters
for n in (1,2,3,4):
    w(f"""
node $F{n} = Func i64x1 a={n} b=0
node $A{n} = LocalGet i64x1 a=0 b=0
node $B{n} = LocalGet i64x1 a=1 b=0
node $P{n} = LocalGet i64x1 a=2 b=0
node $K3_{n} = ConstI64 i64x1 const_i64=3
node $Nn_{n} = ConstI64 i64x1 const_i64={n}
node $W{n} = ShrU i64x1 a=$B{n} b=$K3_{n}
node $C{n} = Div i64x1 a=$W{n} b=$Nn_{n}
node $CB{n} = Shl i64x1 a=$C{n} b=$K3_{n}""")
    for k in range(n):
        w(f"node $ko{n}_{k} = ConstI64 i64x1 const_i64={k}")
        w(f"node $off{n}_{k} = Mul i64x1 a=$CB{n} b=$ko{n}_{k}")
        w(f"node $ad{n}_{k} = Add i64x1 a=$A{n} b=$off{n}_{k}")
        w(f"node $ca{n}_{k} = CallArg i64x1 a=$P{n} b=none")
        w(f"node $h{n}_{k} = TaskSpawn i64x1 a=0 b=$ad{n}_{k} c=$C{n}")
    w(f"node $s{n}_acc = ConstI64 i64x1 const_i64=0")
    prev=f"s{n}_acc"
    for k in range(n):
        w(f"node $j{n}_{k} = TaskJoin i64x1 a=$h{n}_{k} b=0")
        w(f"node $x{n}_{k} = BitXor i64x1 a=${prev} b=$j{n}_{k}")
        prev=f"x{n}_{k}"
    w(f"node $E{n} = End i64x1 a=${prev} b=1")
print("\n".join(out))
