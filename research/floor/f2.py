import sys; from lib import *
NAME=sys.argv[1]; OPT=dict(a.split('=') for a in sys.argv[2:])
N=int(OPT.get('n',8)); BND=OPT.get('bnd','len'); MLOC=int(OPT.get('mloc',0)); BASEL=int(OPT.get('basel',0))
f=Fn(0,1)
f.set(1,0); f.set(2,0)
if BND=='local': f.set(6,f.shl(f.shr(f.get(0),6),3))
def quote_r(w):
    t=f.xor(w,rep(0x22))
    return f.and_(f.sub(H,t),H)
f.block(); f.loop("PROOF_LB")
i=f.get(1)
lim=f.get(6) if BND=='local' else f.and_(f.get(0),-64)
f.brif(f.mnot(f.lt(f.shl(i,3),lim)),1)
acc=None
for k in range(8):
    w=f.load(0,f.add(i,k))
    acc=gather(f,quote_r(w),acc,k)
M=acc
if MLOC: f.set(9,M)
m=f.get(9) if MLOC else M
j=f.get(2)
for s in range(N):
    pos,m2=tzstep(f,m)
    f.store(2,f.add(j,s),f.add(f.shl(i,3),pos))
    if MLOC: f.set(9,m2); m=f.get(9)
    else: m=m2
f.if_(f.eq(m,0))
f.set(2,f.add(j,popcnt(f,M)))
f.else_()
f.set(2,f.add(j,N)); f.set(9,m)
f.block(); f.loop("PROOF_LB")
r=f.get(9); f.brif(f.eq(r,0),1)
pos,r2=tzstep(f,r)
jj=f.get(2)
f.store(2,jj,f.add(f.shl(f.get(1),3),pos))
f.set(2,f.add(jj,1)); f.set(9,r2)
f.br(0); f.end(); f.end()
f.end()
f.set(1,f.add(i,8))
f.br(0)
f.end(); f.end()
f.end(f.get(2),1)
open(NAME+".rls","w").write(module([f],0,sym="fl",data=[dbtab()])[0])
