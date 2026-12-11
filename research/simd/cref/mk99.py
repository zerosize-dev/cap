s=open('s97.c').read()
a=s.index("__attribute__((noinline)) static int64_t evloop(")
b=s.index("  out: E->t=t;",a)
newfn=r'''__attribute__((noinline)) static int64_t evloop(const uint8_t *s, int64_t end, const uint64_t *GEV, const uint64_t *GSC, const uint64_t *GPC, int64_t *tp, int64_t *st, size_t stl, int64_t *QP, int64_t **QR, EVS *E){
  int64_t t=E->t,d=E->d,sslot=E->sslot,cc=E->cc,inc=E->inc; uint64_t bad=E->bad; int nq=E->nq; int64_t ERR=0;
  // class: 0 num, 1 str, 2 '{', 3 '[', 4 '}', 5 ']', 6 t, 7 f, 8 n
  static uint8_t CLS[256]; static int ci=0;
  static const int64_t TW[9]={7LL<<56,6LL<<56,0,0,0,0,(8LL<<56)|1,8LL<<56,9LL<<56};
  static const int64_t PM[9]={-1,-1,0,0,0,0,0,0,0};
  static const uint64_t LM[9]={0,0,0,0,0,0,0xFFFFFFFFULL,0xFFFFFFFFFFULL,0xFFFFFFFFULL};
  static const uint64_t LX[9]={0,0,0,0,0,0,0x65757274ULL,0x65736c6166ULL,0x6c6c756eULL};
  static const uint8_t LL[9]={0,0,0,0,0,0,4,5,4};
  if(!ci){ for(int k=0;k<256;k++) CLS[k]=0; CLS['"']=1; CLS['{']=2; CLS['[']=3; CLS['}']=4; CLS[']']=5; CLS['t']=6; CLS['f']=7; CLS['n']=8; ci=1; }
  int64_t nb=(end>>6)+1;
  for(int64_t blk=0; blk<nb; blk++){ int64_t off=blk<<6; uint64_t ev=GEV[blk], SC=GSC[blk], PC=GPC[blk];
    if(sslot>=0 && SC){ int64_t e=off+__builtin_ctzll(SC); tp[sslot+1]=e-(tp[sslot]&0xFFFFFFFFFFFFFFLL); sslot=-1; }
    while(ev){
      int i=__builtin_ctzll(ev); int64_t p=off+i; ev&=ev-1; unsigned c=s[p]; unsigned k=CLS[c];
      if(__builtin_expect(k-2u<4u,0)){
        if(k>=4){ if(d<=0){ ERR=-40; goto out; }
          d-=2; int64_t so=st[d], pk=st[d+1]; uint64_t ow=tp[so]; bad|=cc|~((ow>>57)^(c>>5));
          tp[t]=((k==4?2LL:4LL)<<56)|so; tp[t+1]=0; tp[so]=ow|t; tp[so+1]=cc>>1; t+=2; cc=pk>>2; inc=pk&3; continue; }
        bad|=((PC>>i)^cc)|(inc&~cc); cc+=inc;
        if(d+2>(int64_t)stl){ ERR=71; goto out; }
        st[d]=t; st[d+1]=(cc<<2)|inc; d+=2; cc=0; inc= k==2 ? 1 : 2; tp[t]=(k==2?1LL:3LL)<<56; t+=2; continue; }
      uint64_t isstr= k==1, isnum= k==0;
      bad|=((PC>>i)^cc)|(inc&~cc&~isstr); cc+=inc;
      uint64_t rest=SC&~((2ULL<<i)-1);
      int64_t w0=TW[k]|((p+(int64_t)isstr)&PM[k]);
      int64_t w1=(off+(int64_t)__builtin_ctzll(rest)-p-1)&-(int64_t)isstr;
      uint64_t lw=rd(s+p)&LM[k]; bad|= (uint64_t)(lw!=LX[k]) | (uint64_t)((k>=6) & !delim(s[p+LL[k]]));
      tp[t]=w0; tp[t+1]=w1;
      if(__builtin_expect(isstr & (rest==0),0)) sslot=t;
      QP[nq]=p; QR[nq]=tp+t; nq+=(int)isnum; t+=2;
      if(__builtin_expect(nq==NB,0)){ int e=numbatch(s,QP,QR,NB); if(e){ ERR=e; goto out; } nq=0; }
    }
  }
'''
s=s[:a]+newfn+s[b:]
open('s99.c','w').write(s)
