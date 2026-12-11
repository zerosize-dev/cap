import os
L=open('s51u.c').read().split('\n')
txt='\n'.join(L)
pre='\n'.join(L[:366])
stage='\n'.join(L[367:395])
assert stage.startswith('  { int64_t xo=noff;')
st=stage.replace('nEV=VS|clo; nSC=SC; nPC=PC;','REV[(xo>>6)&3]=VS|clo; RSC[(xo>>6)&3]=SC; RPC[(xo>>6)&3]=PC;')
a=txt.index("    if(sslot>=0 && SC){", txt.index("uint64_t ev=nEV"))
b=txt.index("\n  }\n  { const uint8_t *e=s+L;",a)
ev=txt[a:b]; post=txt[b+len("\n  }\n"):]
D=int(os.environ['D'])
out=pre+f'''
  uint64_t REV[4],RSC[4],RPC[4]; int64_t noff;
  for(noff=0; noff<64*{D} && noff<=end; noff+=64)
'''+st+f'''
  for(int64_t off=0; off<=end; off+=64){{
    uint64_t ev=REV[(off>>6)&3], SC=RSC[(off>>6)&3], PC=RPC[(off>>6)&3];
    noff=off+64*{D};
    if(noff<=end)
'''+st+'\n'+ev+'\n  }\n'+post
open(f's55d{D}.c','w').write(out)
