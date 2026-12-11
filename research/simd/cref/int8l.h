// Integer lane, 8 numbers: up to 15 digits (14 when negative), no dot/exponent. Two gathers, no divide.
static inline __attribute__((always_inline)) __mmask8 int8l(const uint8_t *s, const int64_t *P, int64_t *const *R, __mmask8 live){
  const __m512i FF=_mm512_set1_epi64(255), ONE=_mm512_set1_epi64(1), C64=_mm512_set1_epi64(64), Z=_mm512_setzero_si512(), M1=_mm512_set1_epi64(-1), E8=_mm512_set1_epi64(8);
  __m512i p=_mm512_maskz_loadu_epi64(live,P);
  __m512i g0=_mm512_mask_i64gather_epi64(Z,live,p,(const void*)s,1);
  __m512i g1=_mm512_mask_i64gather_epi64(Z,live,_mm512_add_epi64(p,E8),(const void*)s,1);
  __mmask8 kneg=_mm512_cmpeq_epi64_mask(_mm512_and_si512(g0,FF),_mm512_set1_epi64('-'));
  __m512i sh=_mm512_maskz_mov_epi64(kneg,E8);
  __m512i w0=_mm512_shrdv_epi64(g0,g1,sh), w1=_mm512_srlv_epi64(g1,sh);
  const __m512i X30=_mm512_set1_epi64(0x3030303030303030LL), H=_mm512_set1_epi64((long long)0x8080808080808080ULL), K76=_mm512_set1_epi64(0x7676767676767676LL);
  __m512i t0=_mm512_xor_si512(w0,X30), t1=_mm512_xor_si512(w1,X30);
  #define NOND8(T) _mm512_and_si512(_mm512_or_si512(_mm512_add_epi64((T),K76),(T)),H)
  __m512i e0=tz8z(NOND8(t0)), e1=tz8z(NOND8(t1));
  __mmask8 f0=_mm512_cmpeq_epi64_mask(e0,E8);
  __m512i len=_mm512_mask_add_epi64(e0,f0,e1,E8);
  __m512i term=_mm512_and_si512(_mm512_srlv_epi64(w0,_mm512_slli_epi64(e0,3)),FF);
  term=_mm512_mask_mov_epi64(term,f0,_mm512_and_si512(_mm512_srlv_epi64(w1,_mm512_slli_epi64(e1,3)),FF));
  const __m512i DLO=_mm512_set1_epi64((1LL<<9)|(1LL<<10)|(1LL<<13)|(1LL<<32)|(1LL<<44)), DHI=_mm512_set1_epi64((1LL<<29)|(1LL<<61));
  __m512i dbit=_mm512_or_si512(_mm512_srlv_epi64(DLO,term),_mm512_srlv_epi64(DHI,_mm512_sub_epi64(term,C64)));
  __m512i lim=_mm512_mask_mov_epi64(_mm512_set1_epi64(15),kneg,_mm512_set1_epi64(14));
  #define LOWB8(C) _mm512_srlv_epi64(M1,_mm512_sub_epi64(C64,_mm512_slli_epi64((C),3)))
  __m512i r0=_mm512_and_si512(t0,LOWB8(_mm512_min_epu64(len,E8)));
  __m512i r1=_mm512_maskz_and_epi64(f0,t1,LOWB8(e1));
  __m512i k=_mm512_sub_epi64(_mm512_set1_epi64(16),len), k8=_mm512_slli_epi64(k,3);
  __mmask8 big=_mm512_cmpge_epu64_mask(k,E8);
  __m512i hi=_mm512_mask_mov_epi64(_mm512_shldv_epi64(r1,r0,k8),big,_mm512_sllv_epi64(r0,_mm512_sub_epi64(k8,C64)));
  __m512i lo=_mm512_maskz_mov_epi64((__mmask8)~big,_mm512_sllv_epi64(r0,k8));
  const __m512i K1=_mm512_set1_epi16(0x010A), K2=_mm512_set1_epi32(0x00010064), K4=_mm512_set1_epi64(10000);
  #define CVI(X) ({ __m512i _x=_mm512_madd_epi16(_mm512_maddubs_epi16((X),K1),K2); _mm512_add_epi64(_mm512_mul_epu32(_x,K4),_mm512_srli_epi64(_x,32)); })
  __m512i V=_mm512_add_epi64(_mm512_mullo_epi64(CVI(lo),_mm512_set1_epi64(100000000)),CVI(hi));
  __mmask8 good = _mm512_test_epi64_mask(dbit,ONE) & _mm512_cmplt_epu64_mask(term,_mm512_set1_epi64(128))
     & _mm512_cmpge_epu64_mask(len,ONE) & _mm512_cmple_epu64_mask(len,lim)
     & ~(_mm512_cmpgt_epu64_mask(len,ONE) & _mm512_cmpeq_epi64_mask(_mm512_and_si512(w0,FF),_mm512_set1_epi64('0')))
     & ~(kneg & _mm512_testn_epi64_mask(V,V))
     & live;
  __m512i val=_mm512_mask_sub_epi64(V,kneg,Z,V);
  __m512i rr0=_mm512_or_si512(p,_mm512_set1_epi64(7LL<<56));
  __m512i rp=_mm512_maskz_loadu_epi64(live,(const void*)R);
  _mm512_mask_i64scatter_epi64(0,good,rp,rr0,1); _mm512_mask_i64scatter_epi64((void*)8,good,rp,val,1);
  return live&~good;
}
