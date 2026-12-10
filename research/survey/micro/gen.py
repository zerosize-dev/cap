#!/usr/bin/env python3
"""Generate Rul 1.2 micro-kernels that isolate individual codegen costs.
usage: gen.py KERNEL > k.rls ; kernels listed in KERNELS.  Each exports  `m(buf, n) -> i64`
(buf = region slot 0; n iterations; n <= 900000 so one LoopBound(1M) suffices)."""
import sys

class G:
    def __init__(self): self.lines=[]; self.k=0
    def n(self, op, lane='i64x1', **kw):
        self.k+=1; nm=f"v{self.k}"
        args=' '.join(f"{a}={b}" for a,b in kw.items())
        self.lines.append(f"node ${nm} = {op} {lane} {args}".rstrip()); return '$'+nm
    def raw(self,s): self.lines.append(s)
    def c(self,v): return self.n('ConstI64',const_i64=v)
    def get(self,s): return self.n('LocalGet',a=s,b=0)
    def set(self,s,v): return self.n('LocalSet',a=s,b=v)
    def bin(self,op,a,b,lane='i64x1'): return self.n(op,lane,a=a,b=b)

def loop_head(g, n_slot=0, i_slot=1):
    """Block/Loop with i<n exit; leaves i on slot1."""
    g.n('Block',a=0,b=0)
    g.n('Loop',proof=2,a=0,b=0)
    i=g.get(i_slot); n=g.get(n_slot)
    lt=g.bin('CmpLt',i,n,'maskx1'); done=g.n('MaskNot','maskx1',a=lt,b=0)
    g.n('BrIf',a=done,b=1)
    return i
def loop_tail(g, step=1, i_slot=1):
    i=g.get(i_slot); s=g.bin('Add',i,g.c(step)); g.set(i_slot,s)
    g.n('Br',a=0,b=0); g.n('End',a=0,b=0); g.n('End',a=0,b=0)

def body(kernel):
    g=G(); helper=False
    # locals: 0=n(param) 1=i 2=acc 3=aux
    g.set(1,g.c(0)); g.set(2,g.c(0)); g.set(3,g.c(1))
    unroll=1; step=1
    if kernel in('u8sum','u8sum_x8','u8sum_x16'):
        unroll={'u8sum':1,'u8sum_x8':8,'u8sum_x16':16}[kernel]; step=unroll
        i=loop_head(g)
        for k in range(unroll):
            ik=g.bin('Add',i,g.c(k)) if k else i
            b=g.n('RegionLoad','u8x1',a=0,b=ik); bi=g.n('Cast',a=b,b=0)
            g.set(2,g.bin('Add',g.get(2),bi))
        loop_tail(g,step)
    elif kernel in('u8sum_elided','u8sum_masked'):
        i=loop_head(g)
        idx=g.bin('BitAnd',i,g.c(65535))
        kw=dict(a=0,b=idx)
        if kernel=='u8sum_elided': kw['proof']=3
        b=g.n('RegionLoad','u8x1',**kw); bi=g.n('Cast',a=b,b=0)
        g.set(2,g.bin('Add',g.get(2),bi)); loop_tail(g)
    elif kernel=='w64sum':
        i=loop_head(g); w=g.n('RegionLoad',a=0,b=i); g.set(2,g.bin('Add',g.get(2),w)); loop_tail(g)
    elif kernel=='w64sum_x4':
        step=4; i=loop_head(g)
        for k in range(4):
            ik=g.bin('Add',i,g.c(k)) if k else i
            w=g.n('RegionLoad',a=0,b=ik); g.set(2,g.bin('Add',g.get(2),w))
        loop_tail(g,4)
    elif kernel=='empty_loop':
        i=loop_head(g); g.set(2,g.bin('Add',g.get(2),i)); loop_tail(g)
    elif kernel in('call_leaf','inline_leaf'):
        i=loop_head(g)
        x=i
        if kernel=='call_leaf': r=g.n('Call',a=0,b=x,c='none')
        else: r=g.bin('Add',g.bin('Mul',x,g.c(3)),g.c(1))
        g.set(2,g.bin('Add',g.get(2),r)); loop_tail(g); helper=True
    elif kernel in('shl_var','shl_const'):
        i=loop_head(g); w=g.n('RegionLoad',a=0,b=i)
        if kernel=='shl_var': sh=g.bin('Shl',g.bin('BitAnd',i,g.c(7)),g.c(3)); v=g.bin('ShrU',w,sh)
        else: v=g.bin('ShrU',w,g.c(24))
        g.set(2,g.bin('Add',g.get(2),v)); loop_tail(g)
    elif kernel=='ctab_u8':   # 256-entry const-data class table lookup per byte
        i=loop_head(g); b=g.n('RegionLoad','u8x1',a=0,b=i); bi=g.n('Cast',a=b,b=0)
        t=g.n('ConstDataLoad','u8x1',a=0,b=bi); ti=g.n('Cast',a=t,b=0)
        g.set(2,g.bin('Add',g.get(2),ti)); loop_tail(g)
    elif kernel=='ctab_u8_proof':
        i=loop_head(g); b=g.n('RegionLoad','u8x1',a=0,b=i); bi=g.n('Cast',a=b,b=0)
        m=g.bin('BitAnd',bi,g.c(255))
        t=g.n('ConstDataLoad','u8x1',proof=4,a=0,b=m); ti=g.n('Cast',a=t,b=0)
        g.set(2,g.bin('Add',g.get(2),ti)); loop_tail(g)
    elif kernel=='cmp_class':  # same classification by 2 compares
        i=loop_head(g); b=g.n('RegionLoad','u8x1',a=0,b=i); bi=g.n('Cast',a=b,b=0)
        q=g.bin('CmpEq',bi,g.c(34),'maskx1'); s=g.bin('CmpEq',bi,g.c(92),'maskx1')
        o=g.bin('MaskOr',q,s,'maskx1'); oi=g.n('Cast',a=o,b=0)
        g.set(2,g.bin('Add',g.get(2),oi)); loop_tail(g)
    elif kernel=='brtable8':
        i=loop_head(g); b=g.n('RegionLoad','u8x1',a=0,b=i); sel=g.bin('BitAnd',g.n('Cast',a=b,b=0),g.c(7))
        for _ in range(10): g.n('Block',a=0,b=0)
        g.n('BrTable',a=sel,b=0)
        for case in range(8):
            g.n('End',a=0,b=0)
            g.set(2,g.bin('Add',g.get(2),g.c(case+1)))
            g.n('Br',a=8-case,b=0)
        g.n('End',a=0,b=0)       # default block end (unused path)
        g.n('End',a=0,b=0)       # out block end
        loop_tail(g)
    elif kernel=='ifchain8':
        i=loop_head(g); b=g.n('RegionLoad','u8x1',a=0,b=i); sel=g.bin('BitAnd',g.n('Cast',a=b,b=0),g.c(7))
        for case in range(8):
            m=g.bin('CmpEq',sel,g.c(case),'maskx1'); g.n('If',a=m,b=0)
            g.set(2,g.bin('Add',g.get(2),g.c(case+1))); g.n('End',a=0,b=0)
        loop_tail(g)
    else: raise SystemExit('unknown kernel '+kernel)
    return g, helper

def main():
    k=sys.argv[1]
    g,helper=body(k)
    fid=1 if helper else 0
    elem='i64' if k.startswith('w64') or k in('shl_var','shl_const') else 'u8'
    hi=1048576
    out=[ "cap NONE" ]
    if k.startswith('ctab'):
        out.append('data seg 0 hex "'+''.join('%02x'%((c in (34,92))+0) for c in range(256))+'"')
    out.append(f'c_export 0 func={fid} sym="m" params=buf_ro(0),i64 ret=i64')
    P=[]
    P.append(f"rule=region_decl target=0 lo={65536 if k=='u8sum_elided' else 0} hi={hi} witness={elem}:plain")
    P.append("rule=loop_bound target=0 lo=0 hi=1000000 witness=0")
    P.append("rule=region_index_in_bounds target=0 lo=0 hi=65536 witness=0")
    P.append("rule=const_data_in_bounds target=0 lo=0 hi=256 witness=0")
    if helper: P.append("rule=func_sig target=0 lo=1 hi=i64 witness=i64"); P.append("rule=func_sig target=1 lo=1 hi=i64 witness=i64")
    else: P.append("rule=func_sig target=0 lo=1 hi=i64 witness=i64")
    if helper: P.append("rule=func_region_effect func=0 slot=none pre=owned post=owned")
    P.append(f"rule=func_region_effect func={fid} slot=0 pre=leased post=leased")
    # data seg appends a ConstDataSeg proof automatically (placed where `data seg` appears) -> keep node proofs before it
    for i,p in enumerate(P): out.append(f"proof {i+1} {p}")
    if k=='brtable8': out.append('br_table 0 default=8 targets=0,1,2,3,4,5,6,7')
    # note: for ctab kernels the data seg line is emitted before proofs above; re-order so node proof ids stay 1..4
    if k.startswith('ctab'):
        ds=out.pop(1); out.append(ds)
    if helper:
        out += ["node $h0 = Func i64x1 a=0 b=0","node $h1 = LocalGet i64x1 a=0 b=0","node $h2 = ConstI64 i64x1 const_i64=3",
                "node $h3 = Mul i64x1 a=$h1 b=$h2","node $h4 = ConstI64 i64x1 const_i64=1","node $h5 = Add i64x1 a=$h3 b=$h4",
                "node $h6 = End i64x1 a=$h5 b=1"]
    out.append(f"node $fm = Func i64x1 a={fid} b=0")
    out += g.lines
    out.append(f"node $ret = LocalGet i64x1 a=2 b=0")
    out.append("node $fe = End i64x1 a=$ret b=1")
    out.append("output $fm")
    print('\n'.join(out))
main()
