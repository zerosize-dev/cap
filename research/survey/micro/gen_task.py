#!/usr/bin/env python3
"""Spawn/join latency + scaling micro: worker(n)= sum_{i<n} i*3 (pure); main spawns W workers, runs one itself, joins all.
usage: gen_task.py W   (W extra worker threads, 0..3)"""
import sys
W=int(sys.argv[1])
L=[]
def n(op,lane='i64x1',**kw):
    n.k+=1; nm=f"v{n.k}"; L.append(f"node ${nm} = {op} {lane} "+' '.join(f"{a}={b}" for a,b in kw.items())); return '$'+nm
n.k=0
def wfunc(fid):
    L.append(f"node $w{fid} = Func i64x1 a={fid} b=0")
    n('LocalSet',a=1,b=n('ConstI64',const_i64=0)); n('LocalSet',a=2,b=n('ConstI64',const_i64=0))
    n('Block',a=0,b=0); n('Loop',proof=2,a=0,b=0)
    i=n('LocalGet',a=1,b=0); nn=n('LocalGet',a=0,b=0)
    lt=n('CmpLt','maskx1',a=i,b=nn); d=n('MaskNot','maskx1',a=lt,b=0); n('BrIf',a=d,b=1)
    acc=n('LocalGet',a=2,b=0); t=n('Mul',a=i,b=n('ConstI64',const_i64=3)); n('LocalSet',a=2,b=n('Add',a=acc,b=t))
    n('LocalSet',a=1,b=n('Add',a=i,b=n('ConstI64',const_i64=1))); n('Br',a=0,b=0); n('End',a=0,b=0); n('End',a=0,b=0)
    r=n('LocalGet',a=2,b=0); L.append(f"node $we{fid} = End i64x1 a={r} b=1")
wfunc(0)
L.append("node $fm = Func i64x1 a=1 b=0")
hs=[]
for k in range(W):
    a0=n('LocalGet',a=0,b=0)
    hs.append(n('TaskSpawn',a=0,b=a0,c='none'))
    n('LocalSet',a=1+k,b=hs[-1])
# main does its share via call
a0=n('LocalGet',a=0,b=0); r=n('Call',a=0,b=a0,c='none'); n('LocalSet',a=5,b=r)
for k in range(W):
    h=n('LocalGet',a=1+k,b=0); j=n('TaskJoin',a=h,b=0)
    n('LocalSet',a=5,b=n('Add',a=n('LocalGet',a=5,b=0),b=j))
res=n('LocalGet',a=5,b=0); L.append(f"node $fe = End i64x1 a={res} b=1")
out=["cap TASK|DIVERGE",'c_export 0 func=1 sym="m" params=buf_ro(0),i64 ret=i64',
"proof 1 rule=region_decl target=0 lo=0 hi=1048576 witness=u8:plain",
"proof 2 rule=loop_bound target=0 lo=0 hi=1000000 witness=0",
"proof 3 rule=func_sig target=0 lo=1 hi=i64 witness=i64",
"proof 4 rule=func_sig target=1 lo=1 hi=i64 witness=i64",
"proof 5 rule=func_region_effect func=0 slot=none pre=owned post=owned",
"proof 6 rule=func_region_effect func=1 slot=0 pre=leased post=leased"]
print('\n'.join(out+L+["output $fm"]))
