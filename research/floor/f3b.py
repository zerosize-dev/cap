# F3b/F4b: pass 1 (events) from f3/f4 pipeline + pass 2 building tape records
import sys, importlib
NAME=sys.argv[1]
OPT=dict(a.split('=') for a in sys.argv[2:])
base=OPT.get('base','f3')   # which pipeline module
sys.argv=[sys.argv[0],NAME+"_p1"]+[a for a in sys.argv[2:] if not a.startswith('base=')]
m=importlib.import_module(base)   # builds pass-1 functions fs (0=hot,1=tail) ; entry fn 2 ignored
from lib import *
fs=m.build()
f_hot,f_tail=fs[0],fs[1]
P2=OPT.get('p2','branch')
# pass2: locals 0=nev 1=E0 2=k 3=jout 4=inq 5=lastopen 6=slotp
f2=Fn(2,2)
f2.set(2,0); f2.set(3,0); f2.set(4,0); f2.set(5,0); f2.set(6,0)
f2.block(); f2.loop("PROOF_LB")
k=f2.get(2)
f2.brif(f2.mnot(f2.lt(k,f2.get(0))),1)
p=f2.load(2,f2.add(f2.get(1),k))
w=f2.load(0,f2.shr(p,3))
b=f2.and_(f2.shr(w,f2.shl(f2.and_(p,7),3)),255)
cls=f2.emit("Cast","i64x1",f2.cdl(2,b,"u8x1"),0)
jo=f2.get(3)
if P2=='branch':
    f2.if_(f2.eq(cls,1))
    # quote
    f2.if_(f2.eq(f2.get(4),0))
    f2.store(2,jo,f2.or_(f2.cdl(1,f2.shl(b,3)),p))     # header
    f2.set(6,f2.add(jo,1)); f2.set(5,p); f2.set(3,f2.add(jo,2)); f2.set(4,1)
    f2.else_()
    f2.store(2,f2.get(6),f2.sub(f2.sub(p,f2.get(5)),1))
    f2.set(4,0)
    f2.end()
    f2.else_()
    f2.store(2,jo,f2.or_(f2.cdl(1,f2.shl(b,3)),p))
    f2.if_(f2.eq(cls,2))
    f2.store(2,f2.add(jo,1),0 if False else f2.c(0))
    f2.set(3,f2.add(jo,2))
    f2.else_()
    f2.set(3,f2.add(jo,1))
    f2.end()
    f2.end()
f2.set(2,f2.add(k,1))
f2.br(0)
f2.end(); f2.end()
f2.end(f2.get(3),1)
# entry
f3=Fn(3,1)
ln=f3.get(0)
E0=f3.add(ln,2)
j=f3.call(0,f3.and_(ln,-64),E0)
f3.set(1,j)
nwt=f3.shr(f3.add(ln,7),3)
f3.if_(f3.mnot(f3.eq(f3.and_(ln,63),0)))
sh=f3.shl(f3.sub(f3.shl(f3.shr(ln,6),3),f3.sub(nwt,8)),3)
f3.set(1,f3.call(1,f3.sub(nwt,8),sh,f3.get(1)))
f3.end()
E0=f3.add(f3.get(0),2)
nev=f3.sub(f3.get(1),E0)
f3.set(2,f3.call(2,nev,E0))
f3.end(f3.get(2),1)
eff={0:[(0,"leased"),(1,"owned"),(2,"owned")],1:[(0,"leased"),(1,"owned"),(2,"owned")],2:[(0,"leased"),(2,"owned")]}
open(NAME+".rls","w").write(module([f_hot,f_tail,f2,f3],3,sym="fl",data=[dbtab(),tagtab_hex(),cls_hex()],effects=eff)[0])
