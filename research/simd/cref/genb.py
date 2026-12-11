import sys
N=int(sys.argv[1])
s=open('s42.c').read()
h="  for(int64_t off=0; off<=end; off+=64){\n"
a=s.index(h)
e1=s.index("    if(sslot>=0 && SC){",a)
e2=s.index("\n  }\n  if(nq)",e1)
stage=s[a+len(h):e1]
ev=s[e1:e2]
stage=stage.replace("SC=quote&~ins, ev=((brk|stt)&~ins)|(quote&ins);","SC=quote&~ins; EVA[k]=((brk|stt)&~ins)|(quote&ins); SCA[k]=SC;")
new=f'''  for(int64_t base=0; base<=end; base+={64*N}){{
    uint64_t EVA[{N}], SCA[{N}]; int nb=0;
    for(int k=0;k<{N};k++){{ int64_t off=base+64*k; if(off>end) break; nb++;
'''+stage+f'''    }}
    for(int k=0;k<nb;k++){{ int64_t off=base+64*k; uint64_t ev=EVA[k], SC=SCA[k];
'''+ev+'''
    }
'''
s=s[:a]+new+s[e2+1:]
open(f's42b{N}.c','w').write(s)
