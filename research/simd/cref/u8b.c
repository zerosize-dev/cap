#include <immintrin.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <x86intrin.h>
#define TS 1
#define TL 2
#define O3 4
#define TLG 8
#define SUR 16
#define O2 32
#define TL1000 64
#define O4 64
#define TC 128
#define CARRY (TS|TL|TC)
static inline __m512i lut16(__m512i idx, const uint8_t t[16]){ return _mm512_shuffle_epi8(_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)t)), idx); }
static const uint8_t U1H[16]={TL,TL,TL,TL,TL,TL,TL,TL,TC,TC,TC,TC,TS|O2,TS,TS|O3|SUR,TS|TLG|TL1000|O4};
static const uint8_t U1L[16]={CARRY|O3|O2|O4,CARRY|O2,CARRY,CARRY,CARRY|TLG,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000,CARRY|TLG|TL1000|SUR,CARRY|TLG|TL1000,CARRY|TLG|TL1000};
static const uint8_t U2H[16]={TS,TS,TS,TS,TS,TS,TS,TS,TL|O2|TC|O3|TL1000|O4,TL|O2|TC|O3|TLG,TL|O2|TC|SUR|TLG,TL|O2|TC|SUR|TLG,TS,TS,TS,TS};
static inline __m512i prevN(__m512i in, __m512i pin, int n){ __m512i idx=_mm512_add_epi8(_mm512_set_epi8(63,62,61,60,59,58,57,56,55,54,53,52,51,50,49,48,47,46,45,44,43,42,41,40,39,38,37,36,35,34,33,32,31,30,29,28,27,26,25,24,23,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1,0),_mm512_set1_epi8(64-n)); return _mm512_permutex2var_epi8(pin,idx,in); }
static inline __m512i utf8blk(__m512i in, __m512i pin){
  __m512i p1=prevN(in,pin,1), m=_mm512_set1_epi8(15);
  __m512i sc=_mm512_and_si512(_mm512_and_si512(lut16(_mm512_and_si512(_mm512_srli_epi16(p1,4),m),U1H), lut16(_mm512_and_si512(p1,m),U1L)), lut16(_mm512_and_si512(_mm512_srli_epi16(in,4),m),U2H));
  __m512i p2=prevN(in,pin,2), p3=prevN(in,pin,3);
  __m512i must=_mm512_or_si512(_mm512_subs_epu8(p2,_mm512_set1_epi8((char)(0xe0-0x80))),_mm512_subs_epu8(p3,_mm512_set1_epi8((char)(0xf0-0x80))));
  return _mm512_xor_si512(_mm512_and_si512(must,_mm512_set1_epi8((char)0x80)),sc);
}
// deferred UTF-8 validation (Keiser-Lemire lookup), run only if some byte >= 0x80.
// prev1..3 come from unaligned loads (ports 2/3) instead of permutes (port 5); relies on 64 zero padding bytes after L.
__attribute__((noinline)) static int utf8_check(const uint8_t *s, int64_t L){
  const __m512i UMAX=_mm512_set_epi8((char)0xbf,(char)0xdf,(char)0xef,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1);
  const __m512i T1H=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U1H)), T1L=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U1L)), T2H=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U2H));
  const __m512i m=_mm512_set1_epi8(15), ones=_mm512_set1_epi8(-1);
  __m512i w0=_mm512_loadu_si512(s);
  __m512i err=utf8blk(w0,_mm512_setzero_si512()), inc=_mm512_maskz_mov_epi8(_mm512_cmpgt_epu8_mask(w0,UMAX),ones);
  for(int64_t o=64; o<=L; o+=64){
    __m512i w=_mm512_loadu_si512(s+o);
    if(!_mm512_movepi8_mask(w)){ err=_mm512_or_si512(err,inc); inc=_mm512_setzero_si512(); continue; }
    __m512i p1=_mm512_loadu_si512(s+o-1), p2=_mm512_loadu_si512(s+o-2), p3=_mm512_loadu_si512(s+o-3);
    __m512i sc=_mm512_ternarylogic_epi32(_mm512_shuffle_epi8(T1H,_mm512_and_si512(_mm512_srli_epi16(p1,4),m)), _mm512_shuffle_epi8(T1L,_mm512_and_si512(p1,m)), _mm512_shuffle_epi8(T2H,_mm512_and_si512(_mm512_srli_epi16(w,4),m)),0x80);
    __m512i must=_mm512_or_si512(_mm512_subs_epu8(p2,_mm512_set1_epi8((char)(0xe0-0x80))),_mm512_subs_epu8(p3,_mm512_set1_epi8((char)(0xf0-0x80))));
    err=_mm512_ternarylogic_epi32(err,_mm512_and_si512(must,_mm512_set1_epi8((char)0x80)),sc,0xF6);   // err | (must80 ^ sc)
    inc=_mm512_maskz_mov_epi8(_mm512_cmpgt_epu8_mask(w,UMAX),ones);
  }
  err=_mm512_or_si512(err,inc);
  return _mm512_test_epi8_mask(err,err)!=0;
}


int main(int c,char**v){ FILE*fp=fopen(v[1],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp); uint8_t*s=calloc(n+256,1); if(fread(s,1,n,fp)){}
 double best=1e18; int r=0; for(int k=0;k<30;k++){ uint64_t t0=__rdtsc(); for(int j=0;j<20;j++){ asm volatile("" :: "r"(s) : "memory"); r+=utf8_check(s,n); } double x=(__rdtsc()-t0)/20.0; if(x<best) best=x; }
 printf("%s utf8_check %.0f cyc (%.2f cyc/block) r=%d\n",v[1],best,best/(n/64.0),r); }
