#!/usr/bin/env python3
"""Micro-kernels: classify every 8-byte word of a file; m(src_words, nwords)->acc.
usage: gen.py KERNEL > k.rls"""
import sys
M64=(1<<64)-1
def s64(v):
    v&=M64
    return v-(1<<64) if v>>63 else v
class G:
    def __init__(s): s.lines=[]; s.k=0; s.cs={}
    def n(s,op,lane='i64x1',**kw):
        s.k+=1; nm=f"v{s.k}"
        a=' '.join(f"{x}={y}" for x,y in kw.items())
        s.lines.append(f"node ${nm} = {op} {lane} {a}".rstrip()); return '$'+nm
    def c(s,v):
        v=s64(v)
        if v not in s.cs: s.cs[v]=s.n('ConstI64',const_i64=v)   # hoisted use is fine; emitter rematerialises
        return s.cs[v]
    def get(s,i): return s.n('LocalGet',a=i,b=0)
    def set(s,i,v): return s.n('LocalSet',a=i,b=v)
    def b(s,op,a,b_,lane='i64x1'): return s.n(op,lane,a=a,b=b_)
    def add(s,a,b_): return s.b('Add',a,b_)
    def band(s,a,b_): return s.b('BitAnd',a,b_)
    def bor(s,a,b_): return s.b('BitOr',a,b_)
    def bxor(s,a,b_): return s.b('BitXor',a,b_)
    def sub(s,a,b_): return s.b('Sub',a,b_)
    def mul(s,a,b_): return s.b('Mul',a,b_)
    def shr(s,a,b_): return s.b('ShrU',a,b_)
    def shl(s,a,b_): return s.b('Shl',a,b_)

K1=0x0101010101010101; H=0x8080808080808080
def build(kern):
    g=G()
    # locals 0=n 1=i 2=acc
    # NOTE consts must be defined at top; emit them lazily inside loop body is ok.
    g.set(1,g.c(0)); g.set(2,g.c(0)); g.set(3,g.c(0))
    g.n('Block',a=0,b=0); g.n('Loop',proof=2,a=0,b=0)
    i=g.get(1); n=g.get(0)
    lt=g.b('CmpLt',i,n,'maskx1'); done=g.n('MaskNot','maskx1',a=lt,b=0)
    g.n('BrIf',a=done,b=1)
    w=g.n('RegionLoad',a=0,b=i)
    def tab(idx,proof=True,u8=True):
        m=g.band(idx,g.c(0xffff if 'tab16' in kern else 255))
        kw=dict(a=0,b=m)
        if proof: kw['proof']=3
        return g.n('ConstDataLoad','u8x1',**kw)
    if kern=='load_only':
        x=w
    elif kern=='swar3':   # quote, backslash, ctrl
        t=g.bxor(w,g.c(0x2222222222222222)); q=g.band(g.band(g.sub(t,g.c(K1)),g.b('BitXor',t,g.c(-1))),g.c(H))
        t=g.bxor(w,g.c(0x5c5c5c5c5c5c5c5c)); b=g.band(g.band(g.sub(t,g.c(K1)),g.b('BitXor',t,g.c(-1))),g.c(H))
        c=g.band(g.band(g.sub(w,g.c(0x2020202020202020)),g.b('BitXor',w,g.c(-1))),g.c(H))
        x=g.bor(g.bor(q,b),c)
    elif kern=='swar3x':   # exact variant (no false positive borrow): ((t&7f..)+7f..|t)&80.. inverted
        def z(t):
            a=g.add(g.band(t,g.c(0x7f7f7f7f7f7f7f7f)),g.c(0x7f7f7f7f7f7f7f7f))
            return g.bxor(g.bor(a,t),g.c(-1))   # high bit set where byte zero
        q=z(g.bxor(w,g.c(0x2222222222222222))); b=z(g.bxor(w,g.c(0x5c5c5c5c5c5c5c5c)))
        # <0x20: ((w&7f..)+0x60..)|w high bit clear
        c=g.bxor(g.bor(g.add(g.band(w,g.c(0x7f7f7f7f7f7f7f7f)),g.c(0x6060606060606060)),w),g.c(-1))
        x=g.band(g.bor(g.bor(q,b),c),g.c(H))
    elif kern in('tab16','tab16np'):
        ts=[tab(g.shr(w,g.c(16*k)) if k else w, proof=(kern=='tab16')) for k in range(4)]
        x=g.bor(g.bor(ts[0],ts[1]),g.bor(ts[2],ts[3])); x=g.n('Cast',a=x,b=0)
    elif kern=='tab16c':  # cast each then or
        ts=[g.n('Cast',a=tab(g.shr(w,g.c(16*k)) if k else w),b=0) for k in range(4)]
        x=g.bor(g.bor(ts[0],ts[1]),g.bor(ts[2],ts[3]))
    elif kern=='tab8':
        ts=[g.n('Cast',a=tab(g.shr(w,g.c(8*k)) if k else w),b=0) for k in range(8)]
        x=g.bor(g.bor(g.bor(ts[0],ts[1]),g.bor(ts[2],ts[3])),g.bor(g.bor(ts[4],ts[5]),g.bor(ts[6],ts[7])))
    elif kern in('dfa8','dfa16'):
        st=g.get(3)
        step=1 if kern=='dfa8' else 2
        for k in range(0,8,step):
            if step==1:
                bb=g.band(g.shr(w,g.c(8*k)) if k else w,g.c(255))
                idx=g.bor(g.shl(st,g.c(8)),bb)
            else:
                bb=g.band(g.shr(w,g.c(8*k)) if k else w,g.c(0xffff))
                idx=g.bor(g.shl(st,g.c(16)),bb)
            st=g.n('Cast',a=g.n('ConstDataLoad','u8x1',a=0,b=idx),b=0)
        g.set(3,st); x=st
    elif kern=='tab16sum':  # add instead of or (no casts needed? still cast)
        ts=[g.n('Cast',a=tab(g.shr(w,g.c(16*k)) if k else w),b=0) for k in range(4)]
        x=g.add(g.add(ts[0],ts[1]),g.add(ts[2],ts[3]))
    elif kern.startswith('hash'):
        bits=int(kern[4:])
        h=g.shr(g.mul(w,g.c(0x9E3779B97F4A7C15)),g.c(64-bits))
        off=g.shl(h,g.c(3))
        st=g.n('ConstDataLoad','i64x1',a=0,b=off)
        x=g.bxor(st,w)
    else: raise SystemExit(kern)
    g.set(2,g.add(g.get(2),x))
    g.set(1,g.add(g.get(1),g.c(1)))
    g.n('Br',a=0,b=0); g.n('End',a=0,b=0); g.n('End',a=0,b=0)
    return g
def main():
    k=sys.argv[1]; g=build(k)
    out=["cap NONE",'c_export 0 func=0 sym="m" params=buf_ro(0),i64 ret=i64']
    P=["rule=region_decl target=0 lo=0 hi=1048576 witness=i64:plain","rule=loop_bound target=0 lo=0 hi=1000000 witness=0"]
    if k.startswith('tab16'): tb=65536
    elif k=='tab8': tb=256
    elif k=='dfa8': tb=16*256
    elif k=='dfa16': tb=4*65536
    elif k.startswith('hash'): tb=(1<<int(k[4:]))*8
    else: tb=0
    P.append(f"rule=const_data_in_bounds target=0 lo=0 hi={max(tb,1)} witness=0")
    P+=["rule=func_sig target=0 lo=1 hi=i64 witness=i64","rule=func_region_effect func=0 slot=0 pre=leased post=leased"]
    for i,p in enumerate(P): out.append(f"proof {i+1} {p}")
    if tb:
        import random
        random.seed(1)
        if k.startswith('dfa'):
            data=bytes(random.getrandbits(2) for _ in range(tb))
        elif k.startswith('tab'):
            n=tb
            def sp(b): return b in(34,92) or b<32
            if k.startswith('tab16'):
                data=bytes(1 if (sp(v&255) or sp(v>>8)) else 0 for v in range(n))
            else: data=bytes(1 if sp(v) else 0 for v in range(n))
        else:
            data=bytes(random.getrandbits(8) for _ in range(tb))
        out.append('data seg 0 hex "'+data.hex()+'"')
    out.append("node $fm = Func i64x1 a=0 b=0")
    out+=g.lines
    out.append("node $ret = LocalGet i64x1 a=2 b=0")
    out.append("node $fe = End i64x1 a=$ret b=1")
    out.append("output $fm")
    print('\n'.join(out))
main()
