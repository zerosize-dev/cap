import sys,struct,collections
s=open(sys.argv[1],'rb').read(); g=open(sys.argv[2],'rb').read()
nb=struct.unpack('<q',g[:8])[0]; G=struct.unpack('<%dQ'%(3*nb),g[8:8+24*nb])
C=collections.Counter(); prev=None; T=collections.Counter()
for b in range(nb):
  ev=G[b]
  while ev:
    i=(ev&-ev).bit_length()-1; ev&=ev-1; c=chr(s[64*b+i]); k=c if c in '"{}[]tfn' else '#'
    C[k]+=1; T[(prev,k)]+=1; prev=k
print(sum(C.values()),C.most_common()); print(T.most_common(12))
