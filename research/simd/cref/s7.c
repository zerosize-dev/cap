#include <stdio.h>
#include <stdlib.h>
// C reference of research/simd S4 (fused stage1 + structure tape), to bound what a better backend could reach.
#include <immintrin.h>
#include <stdint.h>
#include <stddef.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
static inline uint64_t eqm(__m512i w, char c){ return _mm512_cmpeq_epi8_mask(w,_mm512_set1_epi8(c)); }
static inline uint64_t setm(__m512i w, __m512i lo, __m512i hi){
  __m512i l=_mm512_and_si512(w,_mm512_set1_epi8(15)), h=_mm512_and_si512(_mm512_srli_epi16(w,4),_mm512_set1_epi8(15));
  return _mm512_test_epi8_mask(_mm512_shuffle_epi8(lo,l),_mm512_shuffle_epi8(hi,h)); }
static __m512i tbl(const char *m, int hi){ uint8_t t[16]={0}; for(int k=0;m[k];k++){ uint8_t x=m[k]; t[hi?x>>4:x&15]|=1<<k;} return _mm512_broadcast_i32x4(_mm_loadu_si128((void*)t)); }
rr fl(const rs *src, rsm *stack, rsm *tape, int64_t L){
  const uint8_t *s=src->ptr; int64_t *st=stack->ptr, *tp=tape->ptr; size_t stl=stack->byte_len/8, tl=tape->byte_len/8;
  __m512i olo=tbl("{}[]:,",0), ohi=tbl("{}[]:,",1), wlo=tbl(" \t\n\r",0), whi=tbl(" \t\n\r",1), blo=tbl("{}[]",0), bhi=tbl("{}[]",1);
  const uint64_t EVEN=0x5555555555555555ULL; uint64_t pe=0,pin=0,psc=0; int64_t t=0,d=0,sst=-1;
  int64_t lim=(int64_t)src->byte_len-64, end=L+63-64; if(end>lim) end=lim;
  // stage 1: value starts + brackets -> ix[], closing quotes -> cq[] (unconditional 8-wide writes)
  static int64_t ix[1<<22], cq[1<<21]; int64_t ni=0, nc=0;
  for(int64_t off=0; off<=end; off+=64){
    __m512i w=_mm512_loadu_si512(s+off);
    uint64_t q=eqm(w,'"'), bs=eqm(w,'\\'), esc=0;
    if(bs|pe){ uint64_t bsl=bs&~pe, fol=(bsl<<1)|pe, odd=bsl&~EVEN&~fol, sm=odd+bsl; pe=sm<odd; esc=(EVEN^(sm<<1))&fol; }
    uint64_t quote=q&~esc, ins=_mm_cvtsi128_si64(_mm_clmulepi64_si128(_mm_cvtsi64_si128(quote),_mm_set1_epi8(-1),0))^pin;
    pin=(uint64_t)((int64_t)ins>>63);
    uint64_t ops=setm(w,olo,ohi), ws=setm(w,wlo,whi), sc=~(ops|ws|q), fl=(sc<<1)|psc; psc=sc>>63;
    uint64_t stt=sc&~fl, brk=setm(w,blo,bhi), ev=((brk|stt)&~ins)|(quote&ins), cl=quote&~ins;
#define EXTRACT(M, A, N) { uint64_t m=M; int cnt=__builtin_popcountll(m); int64_t n0=N; \
      for(int k=0;k<8;k++){ A[n0+k]=off+__builtin_ctzll(m); m&=m-1; } \
      if(cnt>8){ for(int k=8;k<16;k++){ A[n0+k]=off+__builtin_ctzll(m); m&=m-1; } \
        if(cnt>16){ int64_t j=n0+16; while(m){ A[j++]=off+__builtin_ctzll(m); m&=m-1; } } } N=n0+cnt; }
    EXTRACT(ev, ix, ni); EXTRACT(cl, cq, nc);
  }
  // stage 2: grammar-driven; container kind kept in the stack entry's low bit (1 = object)
  int64_t k=0, i=0; ix[ni]=0; ix[ni+1]=0;
  int64_t p; int c;
#define NEXT() (p=ix[i++], c=s[p])
#define CHK() if((size_t)t+1>=tl) goto oob
  if(getenv("DBG")) for(int j=0;j<6;j++) fprintf(stderr,"ix[%d]=%ld c=%c ni=%ld\n",j,ix[j],s[ix[j]],ni);
  NEXT();
value:
  if(c=='"'){ int64_t e=cq[k++]; CHK(); tp[t]=(6LL<<56)|(p+1); tp[t+1]=e-p-1; t+=2; goto after_value; }
  if(c=='{'){ if((size_t)d>=stl) goto oob; CHK(); st[d++]=t*2+1; tp[t]=1LL<<56; tp[t+1]=0; t+=2; NEXT();
    if(c=='}') goto close; goto key; }
  if(c=='['){ if((size_t)d>=stl) goto oob; CHK(); st[d++]=t*2; tp[t]=3LL<<56; tp[t+1]=0; t+=2; NEXT();
    if(c==']') goto close; goto value; }
  CHK(); tp[t]=(7LL<<56)|p; tp[t+1]=0; t+=2;
after_value:
  if(d==0 || i>=ni) goto done;
  NEXT();
  if((c|32)==125) goto close;
  if(st[d-1]&1) goto key; goto value;
key:
  if(c!='"') { if(getenv("DBG")) fprintf(stderr,"i=%ld ni=%ld d=%ld k=%ld\n",i,ni,d,k); return (rr){72,0,(uint64_t)(p*1000+c)};}
  { int64_t e=cq[k++]; CHK(); tp[t]=(5LL<<56)|(p+1); tp[t+1]=e-p-1; t+=2; }
  NEXT(); goto value;
close:
  { int64_t x=st[--d]>>1; CHK(); tp[t]=((int64_t)(5-(c>>4))<<56)|x; tp[t+1]=0; tp[x]|=t; t+=2; goto after_value; }
done:
  return (rr){0,0,(uint64_t)t};
oob: return (rr){71,0,0};
}
