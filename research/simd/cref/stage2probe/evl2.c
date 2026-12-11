#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
static inline uint64_t rd(const uint8_t *s){ uint64_t w; memcpy(&w,s,8); return w; }
static inline int delim(unsigned c){ const uint64_t LO=(1ULL<<0)|(1ULL<<9)|(1ULL<<10)|(1ULL<<13)|(1ULL<<32)|(1ULL<<44), HI=(1ULL<<29)|(1ULL<<61);
  uint64_t m = LO ^ ((LO^HI) & (0-(uint64_t)((c>>6)&1))); return (int)((m>>(c&63)) & 1) & (c<128); }
#define NB 64
__attribute__((noinline)) int64_t loop(const uint8_t *s, int64_t end, const uint64_t *GEV, const uint64_t *GSC, const uint64_t *GPC, int64_t *tp, int64_t *st, int64_t *QP, int64_t **QR, uint64_t *badp){
  int64_t t=0,d=0,sslot=-1,cc=0,inc=2; uint64_t bad=0; int nq=0; long nnum=0;
  for(int64_t base=0; base<=end; base+=512){
    for(int k=0;k<8;k++){ int64_t off=base+64*k; if(off>end) break; uint64_t ev=GEV[(base>>6)+k], SC=GSC[(base>>6)+k], PC=GPC[(base>>6)+k];
    if(sslot>=0 && SC){ int64_t e=off+__builtin_ctzll(SC); tp[sslot+1]=e-(tp[sslot]&0xFFFFFFFFFFFFFFLL); sslot=-1; }
    while(ev){
      int i=__builtin_ctzll(ev); int64_t p=off+i; ev&=ev-1; int c=s[p];
      if(c=='"'){ bad|=(PC>>i)^cc; cc+=inc; uint64_t rest=SC&~((2ULL<<i)-1);
        if(__builtin_expect(!rest,0)){ tp[t]=(6LL<<56)|(p+1); sslot=t; t+=2; continue; }
        tp[t]=(6LL<<56)|(p+1); tp[t+1]=off+__builtin_ctzll(rest)-p-1; t+=2; continue; }
      if((c|32)==125){ if(d<=0) return -40;
        d-=2; int64_t so=st[d], pk=st[d+1]; uint64_t ow=tp[so]; bad|=cc|~((ow>>57)^((unsigned)c>>5));
        tp[t]=((c=='}'?2LL:4LL)<<56)|so; tp[t+1]=0; tp[so]=ow|t; tp[so+1]=cc>>1; t+=2; cc=pk>>2; inc=pk&3; continue; }
      bad|=((PC>>i)^cc)|(inc&~cc);
      cc+=inc;
      if((c|32)==123){ st[d]=t; st[d+1]=(cc<<2)|inc; d+=2; cc=0; inc= c=='{' ? 1 : 2; tp[t]=(c=='{'?1LL:3LL)<<56; t+=2; continue; }
      if(c=='t'){ if((rd(s+p)&0xFFFFFFFF)!=0x65757274 || !delim(s[p+4])) return -10; tp[t]=(8LL<<56)|1; tp[t+1]=0; t+=2; continue; }
      if(c=='f'){ if((rd(s+p)&0xFFFFFFFFFFULL)!=0x65736c6166ULL || !delim(s[p+5])) return -12; tp[t]=(8LL<<56); tp[t+1]=0; t+=2; continue; }
      if(c=='n'){ if((rd(s+p)&0xFFFFFFFF)!=0x6c6c756e || !delim(s[p+4])) return -14; tp[t]=(9LL<<56); tp[t+1]=0; t+=2; continue; }
      QP[nq]=p; QR[nq]=tp+t; t+=2; if(++nq==NB){ nq=0; nnum+=NB; }
    } } }
  *badp=bad; return t;
}

static unsigned char CL[256];
__attribute__((noinline)) int64_t loop2(const uint8_t *s, int64_t end, const uint64_t *GEV, const uint64_t *GSC, const uint64_t *GPC, int64_t *tp, int64_t *st, int64_t *QP, int64_t **QR, uint64_t *badp){
  static void* JT[8]={&&Lnum,&&Lq,&&Lclo,&&Lclo,&&Lopn,&&Lopn,&&Lt,&&Lf};
  static void* JT2[2]={&&Lnum,&&Ln};
  int64_t t=0,d=0,sslot=-1,cc=0,inc=2; uint64_t bad=0; int nq=0; long nnum=0;
  uint64_t ev,SC,PC; int64_t off,p; int i,c;
  for(int64_t base=0; base<=end; base+=512){
    for(int k=0;k<8;k++){ off=base+64*k; if(off>end) break; ev=GEV[(base>>6)+k]; SC=GSC[(base>>6)+k]; PC=GPC[(base>>6)+k];
    if(sslot>=0 && SC){ int64_t e=off+__builtin_ctzll(SC); tp[sslot+1]=e-(tp[sslot]&0xFFFFFFFFFFFFFFLL); sslot=-1; }
#define NEXT if(!ev) goto Ldone; i=__builtin_ctzll(ev); p=off+i; ev&=ev-1; c=s[p]; goto *JT[CL[c]];
    NEXT
    Lq: { bad|=(PC>>i)^cc; cc+=inc; uint64_t rest=SC&~((2ULL<<i)-1);
        tp[t]=(6LL<<56)|(p+1);
        if(__builtin_expect(!rest,0)){ sslot=t; t+=2; NEXT }
        tp[t+1]=off+__builtin_ctzll(rest)-p-1; t+=2; NEXT }
    Lclo: { if(d<=0) return -40;
        d-=2; int64_t so=st[d], pk=st[d+1]; uint64_t ow=tp[so]; bad|=cc|~((ow>>57)^((unsigned)c>>5));
        tp[t]=((c=='}'?2LL:4LL)<<56)|so; tp[t+1]=0; tp[so]=ow|t; tp[so+1]=cc>>1; t+=2; cc=pk>>2; inc=pk&3; NEXT }
    Lopn: { bad|=((PC>>i)^cc)|(inc&~cc); cc+=inc;
        st[d]=t; st[d+1]=(cc<<2)|inc; d+=2; cc=0; inc= c=='{' ? 1 : 2; tp[t]=(c=='{'?1LL:3LL)<<56; t+=2; NEXT }
    Lt: { bad|=((PC>>i)^cc)|(inc&~cc); cc+=inc;
        if((rd(s+p)&0xFFFFFFFF)!=0x65757274 || !delim(s[p+4])) return -10; tp[t]=(8LL<<56)|1; tp[t+1]=0; t+=2; NEXT }
    Lf: { bad|=((PC>>i)^cc)|(inc&~cc); cc+=inc;
        if((rd(s+p)&0xFFFFFFFFFFULL)!=0x65736c6166ULL || !delim(s[p+5])) return -12; tp[t]=(8LL<<56); tp[t+1]=0; t+=2; NEXT }
    Ln: { bad|=((PC>>i)^cc)|(inc&~cc); cc+=inc;
        if((rd(s+p)&0xFFFFFFFF)!=0x6c6c756e || !delim(s[p+4])) return -14; tp[t]=(9LL<<56); tp[t+1]=0; t+=2; NEXT }
    Lnum: { if(c=='n') goto Ln; bad|=((PC>>i)^cc)|(inc&~cc); cc+=inc;
        QP[nq]=p; QR[nq]=tp+t; t+=2; if(++nq==NB){ nq=0; nnum+=NB; } NEXT }
    Ldone:; } }
  *badp=bad; return t;
}

#include <x86intrin.h>
int main(int argc,char**argv){
  CL['"']=1; CL['}']=2; CL[']']=3; CL['{']=4; CL['[']=5; CL['t']=6; CL['f']=7;
  FILE*f=fopen(argv[1],"rb"); fseek(f,0,2); long L=ftell(f); fseek(f,0,0); uint8_t*s=calloc(L+128,1); if(fread(s,1,L,f)){} fclose(f);
  f=fopen(argv[2],"rb"); long nb; if(fread(&nb,8,1,f)){} uint64_t*G=malloc(3*nb*8); if(fread(G,8,3*nb,f)){} fclose(f);
  int64_t *tp=calloc(2*L+64,8), *tp2=calloc(2*L+64,8), *st=calloc(1<<16,8), QP[NB]; int64_t *QR[NB]; uint64_t bad,bad2;
  uint64_t m1=-1,m2=-1; int64_t t1=0,t2=0;
  for(int r=0;r<40;r++){ uint64_t a=__rdtsc(); t1=loop(s,L-1,G,G+nb,G+2*nb,tp,st,QP,QR,&bad); uint64_t b=__rdtsc(); t2=loop2(s,L-1,G,G+nb,G+2*nb,tp2,st,QP,QR,&bad2); uint64_t c=__rdtsc();
    if(b-a<m1)m1=b-a; if(c-b<m2)m2=c-b; }
  printf("t=%ld/%ld bad=%lu/%lu same=%d  base=%lu thr=%lu ratio=%.3f\n",(long)t1,(long)t2,bad&1,bad2&1,memcmp(tp,tp2,t1*8)==0,m1,m2,(double)m2/m1);
}
