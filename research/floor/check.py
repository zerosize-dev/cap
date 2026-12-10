#!/usr/bin/env python3
import os
DATA=os.environ.get("DATA","/home/user/cap/bench/data/%s.json")
"""ctypes harness: check.py LIB SYMBOL RUNG FILE...   verifies result/tape against reference"""
import ctypes, sys, re
class rs(ctypes.Structure): _fields_=[("ptr",ctypes.c_void_p),("byte_len",ctypes.c_size_t)]
class rr(ctypes.Structure): _fields_=[("status",ctypes.c_int32),("reserved",ctypes.c_uint32),("bits",ctypes.c_uint64)]
TAG_STR=1<<60
def run(lib,sym,data):
    n=len(data); nw=(n>>3)+2
    buf=(ctypes.c_uint64*(nw+64))(); ctypes.memmove(buf,data,n)
    st=(ctypes.c_uint64*2048)(); tw=2*n+2; tape=(ctypes.c_uint64*tw)()
    f=getattr(ctypes.CDLL(lib),sym); f.restype=rr; f.argtypes=[ctypes.POINTER(rs),ctypes.POINTER(rs),ctypes.POINTER(rs),ctypes.c_int64]
    a=rs(ctypes.addressof(buf),nw*8); b=rs(ctypes.addressof(st),2048*8); c=rs(ctypes.addressof(tape),tw*8)
    r=f(a,b,c,n); return r,tape
def ref_masks(d):
    """returns lists for reference: quotes (ignoring escapes), in-string via quote parity, structurals, scalar starts"""
    quotes=[i for i,b in enumerate(d) if b==0x22]
    return quotes
def ref_f3(d,esc):
    # byte state machine; esc=True: honour backslash escapes inside strings
    ev=[]; instr=False; i=0; n=len(d); prev_scalar=False
    open_=0
    while i<n:
        b=d[i]
        if instr:
            if esc and b==0x5c: i+=2; continue
            if b==0x22:
                instr=False; ev.append(('close',i,open_))
        else:
            if b==0x22: instr=True; open_=i; ev.append(('open',i))
            elif b in b'{[}]': ev.append(('st',i,b))
            elif b in b':, \t\r\n': pass
            else:
                # scalar start: first byte of a run of non-structural non-ws non-quote
                if i==0 or not (d[i-1] not in b'{[}]:," \t\r\n' and True) : ev.append(('sc',i))
                elif d[i-1]==0x22 : pass
        i+=1
    return ev

def check_f2(lib,sym,d):
    r,tape=run(lib,sym,d)
    q=[i for i,b in enumerate(d) if b==0x22]
    assert r.status==0,r.status
    if r.bits!=len(q): return "count %d != %d"%(r.bits,len(q))
    for k in range(len(q)//2):
        o,c=q[2*k],q[2*k+1]
        if tape[2*k]!=(TAG_STR|o) or tape[2*k+1]!=c-o-1: return "rec %d: %x %d vs %d %d"%(k,tape[2*k],tape[2*k+1],o,c-o-1)
    return "OK"

def ref_events(d,esc=False):
    ev=[]; instr=False; i=0; n=len(d); prevsc=False
    STR=set(b'{}[]:," \t\r\n')
    while i<n:
        b=d[i]
        if instr:
            if esc and b==0x5c: i+=2; continue
            if b==0x22: instr=False; ev.append(i); prevsc=False
            i+=1; continue
        if b==0x22: instr=True; ev.append(i); prevsc=False
        elif b in b'{[}]': ev.append(i); prevsc=False
        elif b in STR: prevsc=False
        else:
            if not prevsc: ev.append(i)
            prevsc=True
        i+=1
    return ev
def check_f3a(lib,sym,d,esc=False):
    r,tape=run(lib,sym,d)
    ev=ref_events(d,esc)
    if r.status: return "status %d"%r.status
    if r.bits!=len(ev): return "count %d != %d"%(r.bits,len(ev))
    for k,e in enumerate(ev):
        if tape[k]!=e: return "ev %d: %d vs %d"%(k,tape[k],e)
    return "OK"


def ref_tape(d,esc=False):
    ev=ref_events(d,esc); out=[]; inq=False; opn=0; slot=0
    T={0x22:1,0x7b:2,0x5b:3,0x7d:4,0x5d:5}
    for p in ev:
        b=d[p]
        if b==0x22:
            if not inq: inq=True; opn=p; slot=len(out); out+= [(1<<60)|p,0]
            else: inq=False; out[slot+1]=p-opn-1
        elif b in T and b!=0x22: out+=[(T[b]<<60)|p,0]
        else: out+=[(6<<60)|p]
    return out
def check_f3b(lib,sym,d,esc=False):
    r,tape=run(lib,sym,d)
    ref=ref_tape(d,esc)
    if r.status: return "status %d"%r.status
    if r.bits!=len(ref): return "words %d != %d"%(r.bits,len(ref))
    for k,e in enumerate(ref):
        if tape[k]!=e: return "w %d: %x vs %x"%(k,tape[k],e)
    return "OK"
if __name__=="__main__":
    lib,sym,rung=sys.argv[1:4]
    for fn in sys.argv[4:]:
        d=open((DATA%fn),"rb").read()
        print(fn,{"f2":check_f2,"f3a":check_f3a,"f3b":check_f3b,"f4b":lambda l,s_,d:check_f3b(l,s_,d,True),"f4a":lambda l,s_,d:check_f3a(l,s_,d,True)}[rung](lib,sym,d))
