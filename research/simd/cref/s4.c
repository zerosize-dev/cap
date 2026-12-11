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
  for(int64_t off=0; off<=end; off+=64){
    __m512i w=_mm512_loadu_si512(s+off);
    uint64_t q=eqm(w,'"'), bs=eqm(w,'\\'), esc=0;
    if(bs|pe){ uint64_t bsl=bs&~pe, fol=(bsl<<1)|pe, odd=bsl&~EVEN&~fol, sm=odd+bsl; pe=sm<odd; esc=(EVEN^(sm<<1))&fol; }
    uint64_t quote=q&~esc, ins=_mm_cvtsi128_si64(_mm_clmulepi64_si128(_mm_cvtsi64_si128(quote),_mm_set1_epi8(-1),0))^pin;
    pin=(uint64_t)((int64_t)ins>>63);
    uint64_t ops=setm(w,olo,ohi), ws=setm(w,wlo,whi), sc=~(ops|ws|q), fl=(sc<<1)|psc; psc=sc>>63;
    uint64_t stt=sc&~fl, brk=setm(w,blo,bhi), qm=quote, ev=((brk|stt)&~ins)|(quote&ins);
    if(sst>-1 && qm){ int64_t e=off+__builtin_ctzll(qm); if((size_t)t+1>=tl) goto oob; tp[t]=(6LL<<56)|(sst+1); tp[t+1]=e-sst-1; t+=2; sst=-1; qm&=qm-1; }
    while(ev){
      int64_t p=off+__builtin_ctzll(ev); ev&=ev-1; int c=s[p];
      if(c=='"'){ int rel=p&63; uint64_t rest= rel==63?0:(qm&~((2ULL<<rel)-1));
        if(!rest){ sst=p; qm=0; continue; }
        uint64_t low=rest&-rest; qm^=low; qm^=1ULL<<rel; ev&=~low; int64_t e=off+__builtin_ctzll(rest);
        if((size_t)t+1>=tl) goto oob; tp[t]=(6LL<<56)|(p+1); tp[t+1]=e-p-1; t+=2; continue; }
      if((c|32)==123){ if((size_t)d>=stl||(size_t)t+1>=tl) goto oob; st[d++]=t; tp[t]=(int64_t)(4-(c>>4))<<56; tp[t+1]=0; t+=2; continue; }
      if((c|32)==125){ if(d<=0||(size_t)t+1>=tl) goto oob; int64_t x=st[--d]; tp[t]=((int64_t)(5-(c>>4))<<56)|x; tp[t+1]=0; tp[x]|=t; t+=2; continue; }
      if((size_t)t+1>=tl) goto oob; tp[t]=(7LL<<56)|p; tp[t+1]=0; t+=2;
    }
  }
  return (rr){0,0,(uint64_t)t};
oob: return (rr){71,0,0};
}
