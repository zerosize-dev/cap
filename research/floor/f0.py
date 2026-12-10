import sys; from rg import *
NAME=sys.argv[1]
f=Fn(0,1)
f.set(6,f.shr(f.get(0),6))   # full 64B blocks
f.set(7,f.shr(f.add(f.get(0),7),3))  # total words
f.set(1,0); f.set(2,0)
f.block(); f.loop("PROOF_LB")
i=f.get(1)
f.brif(f.mnot(f.lt(i,f.get(6))),1)
b=f.shl(i,3)
acc=f.get(2)
for k in range(8):
    acc=f.xor(acc,f.load(0,f.add(b,k)))
f.set(2,acc)
f.set(1,f.add(i,1))
f.br(0)
f.end(); f.end()
# tail words
f.set(1,f.shl(f.get(6),3))
f.block(); f.loop("PROOF_LB")
i=f.get(1)
f.brif(f.mnot(f.lt(i,f.get(7))),1)
f.set(2,f.xor(f.get(2),f.load(0,i)))
f.set(1,f.add(i,1))
f.br(0)
f.end(); f.end()
f.end(f.get(2),1)
open(NAME+".rls","w").write(module([f],0,sym="fl")[0])
