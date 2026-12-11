import sys
s=open('s94.c').read()
lines=s.split('\n')
a=lines.index("  if(3*NCONT >= NEVT){")
b=lines.index("  } else {")
body_handlers=r'''
      if(c=='"'){ bad|=(PC>>i)^cc; cc+=inc; uint64_t rest=SC&~((2ULL<<i)-1);
        if(__builtin_expect(!rest,0)){ tp[t]=(6LL<<56)|(p+1); sslot=t; t+=2; DISP(X); }
        tp[t]=(6LL<<56)|(p+1); tp[t+1]=off+__builtin_ctzll(rest)-p-1; t+=2; DISP(X); }
      if((c|32)==125){ if(d<=0) return (rr){0,0,(uint64_t)-40};
        d-=2; int64_t so=st[d], pk=st[d+1]; uint64_t ow=tp[so]; bad|=cc|~((ow>>57)^((unsigned)c>>5));
        tp[t]=((c=='}'?2LL:4LL)<<56)|so; tp[t+1]=0; tp[so]=ow|t; tp[so+1]=cc>>1; t+=2; cc=pk>>2; inc=pk&3; DISP(X); }
      bad|=((PC>>i)^cc)|(inc&~cc);
      cc+=inc;
      if((c|32)==123){ if(d+2>(int64_t)stl) return (rr){71,0,0};
        st[d]=t; st[d+1]=(cc<<2)|inc; d+=2; cc=0; inc= c=='{' ? 1 : 2; tp[t]=(c=='{'?1LL:3LL)<<56; t+=2; DISP(X); }
      if(c=='t'){ if((rd(s+p)&0xFFFFFFFF)!=0x65757274 || !delim(s[p+4])) return (rr){0,0,(uint64_t)-10}; tp[t]=(8LL<<56)|1; tp[t+1]=0; t+=2; DISP(X); }
      if(c=='f'){ if((rd(s+p)&0xFFFFFFFFFFULL)!=0x65736c6166ULL || !delim(s[p+5])) return (rr){0,0,(uint64_t)-12}; tp[t]=(8LL<<56); tp[t+1]=0; t+=2; DISP(X); }
      if(c=='n'){ if((rd(s+p)&0xFFFFFFFF)!=0x6c6c756e || !delim(s[p+4])) return (rr){0,0,(uint64_t)-14}; tp[t]=(9LL<<56); tp[t+1]=0; t+=2; DISP(X); }
      QP[nq]=p; QR[nq]=tp+t; t+=2; if(++nq==NB){ int e=numbatch(s,QP,QR,NB); if(e) return (rr){0,0,(uint64_t)(int64_t)e}; nq=0; }
      DISP(X);
'''
def state(X):
  return ("  S_%s: { NEXTEV();\n"%X)+body_handlers.replace("DISP(X)","DISP_%s()"%X)+"  }\n"
new=r'''  if(3*NCONT >= NEVT){
  { int64_t nb=(end>>6)+1, blk=0, off=0; uint64_t ev=GEV[0], SC=GSC[0], PC=GPC[0]; int i; int64_t p; int c;
  #define NEXTEV() for(;;){ if(__builtin_expect(ev!=0,1)){ i=__builtin_ctzll(ev); ev&=ev-1; p=off+i; c=s[p]; break; } \
      if(++blk>=nb) goto S_DONE; off=blk<<6; ev=GEV[blk]; SC=GSC[blk]; PC=GPC[blk]; \
      if(sslot>=0 && SC){ int64_t e_=off+__builtin_ctzll(SC); tp[sslot+1]=e_-(tp[sslot]&0xFFFFFFFFFFFFFFLL); sslot=-1; } }
  #define DSEL() { if(inc==1){ if(cc&1) goto S_OV; goto S_OK; } goto S_AV; }
  #define DISP_OK() DSEL()
  #define DISP_OV() DSEL()
  #define DISP_AV() DSEL()
  #define DISP_R() DSEL()
  if(sslot>=0 && SC){ int64_t e_=__builtin_ctzll(SC); tp[sslot+1]=e_-(tp[sslot]&0xFFFFFFFFFFFFFFLL); sslot=-1; }
  goto S_R;
'''+state("R")+state("OK")+state("OV")+state("AV")+r'''  S_DONE: ;
  }
'''
s='\n'.join(lines[:a])+'\n'+new+'\n'.join(lines[b:])
open('s95.c','w').write(s)
s2=s.replace("if(3*NCONT >= NEVT){","if(1){",1); open('s95s.c','w').write(s2)
