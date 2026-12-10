import sys; from rg import *
M7=0x7f7f7f7f7f7f7f7f; ONES=0x0101010101010101
def rep(b): return int.from_bytes(bytes([b])*8,'little')
NAME=sys.argv[1]; OPT=dict(a.split('=') for a in sys.argv[2:])
CM=OPT.get('cm','imm'); U=int(OPT.get('u',8))
f=Fn(0,1); f.constmode=CM
def nonmatch(w):
    L=f.and_(w,M7); x=f.xor(L,rep(0x22)); y=f.add(x,M7); return f.or_(y,w)   # hibit set = not a quote
f.set(6,f.shr(f.get(0),6)); f.set(7,f.shr(f.add(f.get(0),7),3))
f.set(1,0); f.set(2,0)
f.block(); f.loop("PROOF_LB")
i=f.get(1)
f.brif(f.mnot(f.lt(i,f.get(6))),1)
b=f.shl(i,3)
acc=None
for k in range(8):
    z=nonmatch(f.load(0,f.add(b,k)))
    t=f.and_(f.shr(z,7),ONES)
    acc=t if acc is None else f.add(acc,t)
f.set(2,f.add(f.get(2),f.shr(f.mul(acc,ONES),56)))
f.set(1,f.add(i,1))
f.br(0)
f.end(); f.end()
f.set(1,f.shl(f.get(6),3))
f.block(); f.loop("PROOF_LB")
i=f.get(1)
f.brif(f.mnot(f.lt(i,f.get(7))),1)
z=nonmatch(f.load(0,i))
f.set(2,f.add(f.get(2),f.shr(f.mul(f.and_(f.shr(z,7),ONES),ONES),56)))
f.set(1,f.add(i,1))
f.br(0)
f.end(); f.end()
f.end(f.sub(f.shl(f.get(7),6-3+0) if False else f.mul(f.get(7),8),f.get(2)),1)
open(NAME+".rls","w").write(module([f],0,sym="fl")[0])
