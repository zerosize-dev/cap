// Vector long lane, 8 numbers: token (after sign) up to 31 bytes, digits+one dot, any number of leading zeros,
// <=19 significant digits.  Dot deleted by a masked one-byte funnel shift; the digit string is then right-aligned
// into a 32-byte field (u0..u3) so leading zeros simply vanish into u0; value = c1*1e16+c2*1e8+c3.
// Floats: double-double product (Vh+Vl)*(PH[nf]+PL[nf]), error < 2^-103|x|; decided unless within 2^-98|x| of a tie.
#include "ddtab32.h"
static inline __attribute__((always_inline)) __mmask8 long8(const uint8_t *s, const int64_t *P, int64_t *const *R, __mmask8 live){
  const __m512i FF=_mm512_set1_epi64(255), ONE=_mm512_set1_epi64(1), C64=_mm512_set1_epi64(64), Z=_mm512_setzero_si512(), M1=_mm512_set1_epi64(-1);
  const __m512i E8=_mm512_set1_epi64(8);
  __m512i p=_mm512_maskz_loadu_epi64(live,P);
  __m512i b0=_mm512_mask_i64gather_epi64(Z,live,p,(const void*)s,1);
  __mmask8 kneg=_mm512_cmpeq_epi64_mask(_mm512_and_si512(b0,FF),_mm512_set1_epi64('-'));
  __m512i q=_mm512_mask_add_epi64(p,kneg,p,ONE);
  __m512i w0=_mm512_mask_i64gather_epi64(Z,live,q,(const void*)s,1);
  __m512i w1=_mm512_mask_i64gather_epi64(Z,live,_mm512_add_epi64(q,E8),(const void*)s,1);
  __m512i w2=_mm512_mask_i64gather_epi64(Z,live,_mm512_add_epi64(q,_mm512_set1_epi64(16)),(const void*)s,1);
  __m512i w3=_mm512_mask_i64gather_epi64(Z,live,_mm512_add_epi64(q,_mm512_set1_epi64(24)),(const void*)s,1);
  const __m512i X30=_mm512_set1_epi64(0x3030303030303030LL), X1E=_mm512_set1_epi64(0x1E1E1E1E1E1E1E1ELL);
  const __m512i H=_mm512_set1_epi64((long long)0x8080808080808080ULL), L7=_mm512_set1_epi64(0x7F7F7F7F7F7F7F7FLL), K76=_mm512_set1_epi64(0x7676767676767676LL);
  #define DOTM(T) ({ __m512i _z=_mm512_xor_si512((T),X1E); _mm512_andnot_si512(_mm512_or_si512(_mm512_add_epi64(_mm512_and_si512(_z,L7),L7),_z),H); })
  #define NOND(T) _mm512_and_si512(_mm512_or_si512(_mm512_add_epi64((T),K76),(T)),H)
  #define LOWB(C) _mm512_srlv_epi64(M1,_mm512_sub_epi64(C64,_mm512_slli_epi64((C),3)))   // C in 0..8
  #define CLAMP8(X) _mm512_min_epi64(_mm512_max_epi64((X),Z),E8)
  __m512i t0=_mm512_xor_si512(w0,X30), t1=_mm512_xor_si512(w1,X30), t2=_mm512_xor_si512(w2,X30), t3=_mm512_xor_si512(w3,X30);
  __m512i dm0=DOTM(t0), dm1=DOTM(t1), dm2=DOTM(t2), dm3=DOTM(t3);
  __m512i e0=tz8z(_mm512_andnot_si512(dm0,NOND(t0))), e1=tz8z(_mm512_andnot_si512(dm1,NOND(t1)));
  __m512i e2=tz8z(_mm512_andnot_si512(dm2,NOND(t2))), e3=tz8z(_mm512_andnot_si512(dm3,NOND(t3)));
  __mmask8 f0=_mm512_cmpeq_epi64_mask(e0,E8), f1=f0&_mm512_cmpeq_epi64_mask(e1,E8), f2=f1&_mm512_cmpeq_epi64_mask(e2,E8);
  __m512i len=e0; len=_mm512_mask_add_epi64(len,f0,e1,E8); len=_mm512_mask_add_epi64(len,f1,e2,_mm512_set1_epi64(16)); len=_mm512_mask_add_epi64(len,f2,e3,_mm512_set1_epi64(24));
  #define BYTEAT(W,E) _mm512_and_si512(_mm512_srlv_epi64((W),_mm512_slli_epi64((E),3)),FF)
  __m512i term=BYTEAT(w0,e0); term=_mm512_mask_mov_epi64(term,f0,BYTEAT(w1,e1)); term=_mm512_mask_mov_epi64(term,f1,BYTEAT(w2,e2)); term=_mm512_mask_mov_epi64(term,f2,BYTEAT(w3,e3));
  __m512i dk0=_mm512_and_si512(dm0,LOWB(CLAMP8(len))), dk1=_mm512_and_si512(dm1,LOWB(CLAMP8(_mm512_sub_epi64(len,E8))));
  __m512i dk2=_mm512_and_si512(dm2,LOWB(CLAMP8(_mm512_sub_epi64(len,_mm512_set1_epi64(16))))), dk3=_mm512_and_si512(dm3,LOWB(CLAMP8(_mm512_sub_epi64(len,_mm512_set1_epi64(24)))));
  __m512i ndots=_mm512_add_epi64(_mm512_add_epi64(_mm512_popcnt_epi64(dk0),_mm512_popcnt_epi64(dk1)),_mm512_add_epi64(_mm512_popcnt_epi64(dk2),_mm512_popcnt_epi64(dk3)));
  __mmask8 hasd=_mm512_cmpeq_epi64_mask(ndots,ONE);
  __m512i dp=_mm512_maskz_mov_epi64(_mm512_test_epi64_mask(dk0,dk0),tz8z(dk0));
  dp=_mm512_mask_add_epi64(dp,_mm512_test_epi64_mask(dk1,dk1),tz8z(dk1),E8);
  dp=_mm512_mask_add_epi64(dp,_mm512_test_epi64_mask(dk2,dk2),tz8z(dk2),_mm512_set1_epi64(16));
  dp=_mm512_mask_add_epi64(dp,_mm512_test_epi64_mask(dk3,dk3),tz8z(dk3),_mm512_set1_epi64(24));
  // delete the dot: bytes at positions <= dp move up one byte
  __m512i dp1=_mm512_maskz_add_epi64(hasd,dp,ONE);
  __m512i r0=_mm512_ternarylogic_epi64(LOWB(CLAMP8(dp1)),_mm512_slli_epi64(t0,8),t0,0xCA);
  __m512i r1=_mm512_ternarylogic_epi64(LOWB(CLAMP8(_mm512_sub_epi64(dp1,E8))),_mm512_shldi_epi64(t1,t0,8),t1,0xCA);
  __m512i r2=_mm512_ternarylogic_epi64(LOWB(CLAMP8(_mm512_sub_epi64(dp1,_mm512_set1_epi64(16)))),_mm512_shldi_epi64(t2,t1,8),t2,0xCA);
  __m512i r3=_mm512_ternarylogic_epi64(LOWB(CLAMP8(_mm512_sub_epi64(dp1,_mm512_set1_epi64(24)))),_mm512_shldi_epi64(t3,t2,8),t3,0xCA);
  // right-align: shift the 32-byte string up by k=32-len bytes; u_i = F_{i-qs}, F_a = shld(r_a, r_{a-1}, bs)
  __m512i k=_mm512_sub_epi64(_mm512_set1_epi64(32),len), bs=_mm512_slli_epi64(_mm512_and_si512(k,_mm512_set1_epi64(7)),3), qs=_mm512_srli_epi64(k,3);
  __m512i F0=_mm512_sllv_epi64(r0,bs), F1=_mm512_shldv_epi64(r1,r0,bs), F2=_mm512_shldv_epi64(r2,r1,bs), F3=_mm512_shldv_epi64(r3,r2,bs);
  __mmask8 q0=_mm512_cmpeq_epi64_mask(qs,Z), q1=_mm512_cmpeq_epi64_mask(qs,ONE), q2=_mm512_cmpeq_epi64_mask(qs,_mm512_set1_epi64(2)), q3=_mm512_cmpeq_epi64_mask(qs,_mm512_set1_epi64(3));
  __m512i u3=_mm512_mask_mov_epi64(_mm512_mask_mov_epi64(_mm512_mask_mov_epi64(_mm512_maskz_mov_epi64(q0,F3),q1,F2),q2,F1),q3,F0);
  __m512i u2=_mm512_mask_mov_epi64(_mm512_mask_mov_epi64(_mm512_maskz_mov_epi64(q0,F2),q1,F1),q2,F0);
  __m512i u1=_mm512_mask_mov_epi64(_mm512_maskz_mov_epi64(q0,F1),q1,F0);
  __m512i u0=_mm512_maskz_mov_epi64(q0,F0);
  const __m512i K1=_mm512_set1_epi16(0x010A), K2=_mm512_set1_epi32(0x00010064), K4=_mm512_set1_epi64(10000);
  #define CV(X) ({ __m512i _x=_mm512_madd_epi16(_mm512_maddubs_epi16((X),K1),K2); _mm512_add_epi64(_mm512_mul_epu32(_x,K4),_mm512_srli_epi64(_x,32)); })
  __m512i c1=CV(u1);
  __m512i V=_mm512_add_epi64(_mm512_add_epi64(_mm512_mullo_epi64(c1,_mm512_set1_epi64(10000000000000000LL)),_mm512_mullo_epi64(CV(u2),_mm512_set1_epi64(100000000))),CV(u3));
  __m512i intd=_mm512_mask_mov_epi64(len,hasd,dp);
  __m512i nf=_mm512_maskz_sub_epi64(hasd,_mm512_sub_epi64(len,dp),ONE);
  const __m512i DLO=_mm512_set1_epi64((1LL<<9)|(1LL<<10)|(1LL<<13)|(1LL<<32)|(1LL<<44)), DHI=_mm512_set1_epi64((1LL<<29)|(1LL<<61));
  __m512i dbit=_mm512_or_si512(_mm512_srlv_epi64(DLO,term),_mm512_srlv_epi64(DHI,_mm512_sub_epi64(term,C64)));
  __mmask8 kint=(__mmask8)~hasd;
  __mmask8 good = _mm512_test_epi64_mask(dbit,ONE) & _mm512_cmplt_epu64_mask(term,_mm512_set1_epi64(128))
     & _mm512_cmplt_epu64_mask(ndots,_mm512_set1_epi64(2))
     & _mm512_cmpge_epu64_mask(intd,ONE)
     & ~(hasd & _mm512_cmpge_epi64_mask(dp,_mm512_sub_epi64(len,ONE)))
     & ~(_mm512_cmpgt_epu64_mask(intd,ONE) & _mm512_cmpeq_epi64_mask(_mm512_and_si512(w0,FF),_mm512_set1_epi64('0')))
     & _mm512_testn_epi64_mask(u0,u0) & _mm512_cmplt_epu64_mask(c1,_mm512_set1_epi64(1000))
     & ~(kint & _mm512_cmpgt_epu64_mask(V,_mm512_add_epi64(_mm512_set1_epi64(INT64_MAX),_mm512_maskz_mov_epi64(kneg,ONE))))
     & live;
  // floats
  const __m512d H0=_mm512_loadu_pd(PH),H1=_mm512_loadu_pd(PH+8),H2=_mm512_loadu_pd(PH+16),H3=_mm512_loadu_pd(PH+24);
  const __m512d L0=_mm512_loadu_pd(PL),L1=_mm512_loadu_pd(PL+8),L2=_mm512_loadu_pd(PL+16),L3=_mm512_loadu_pd(PL+24);
  __mmask8 hi=_mm512_cmpge_epu64_mask(nf,_mm512_set1_epi64(16));
  __m512d Ph=_mm512_mask_mov_pd(_mm512_permutex2var_pd(H0,nf,H1),hi,_mm512_permutex2var_pd(H2,nf,H3));
  __m512d Pl=_mm512_mask_mov_pd(_mm512_permutex2var_pd(L0,nf,L1),hi,_mm512_permutex2var_pd(L2,nf,L3));
  __m512d Vh=_mm512_cvtepu64_pd(V);
  __m512d Vl=_mm512_cvtepi64_pd(_mm512_sub_epi64(V,_mm512_cvtpd_epu64(Vh)));
  __m512d pp=_mm512_mul_pd(Vh,Ph), ee=_mm512_fmsub_pd(Vh,Ph,pp);
  __m512d cc=_mm512_fmadd_pd(Vh,Pl,_mm512_fmadd_pd(Vl,Ph,ee));
  __m512d sd=_mm512_add_pd(pp,cc), tt=_mm512_sub_pd(cc,_mm512_sub_pd(sd,pp));
  __m512i si=_mm512_castpd_si512(sd);
  __m512d hu=_mm512_mul_pd(_mm512_castsi512_pd(_mm512_and_si512(si,_mm512_set1_epi64(0x7FF0000000000000LL))),_mm512_set1_pd(0x1p-53));
  __m512d gap=_mm512_abs_pd(_mm512_sub_pd(_mm512_abs_pd(tt),hu));
  __mmask8 vz=_mm512_testn_epi64_mask(V,V);
  __mmask8 fok=(_mm512_cmp_pd_mask(gap,_mm512_mul_pd(sd,_mm512_set1_pd(0x1p-98)),_CMP_GT_OQ) & _mm512_test_epi64_mask(si,_mm512_set1_epi64(0x000FFFFFFFFFFFFFLL))) | vz;
  good &= kint | fok;
  __m512i sign=_mm512_maskz_mov_epi64(kneg,_mm512_set1_epi64(INT64_MIN));
  __mmask8 negz=kint&kneg&vz, asint=kint&~negz;
  __m512i val=_mm512_mask_mov_epi64(_mm512_or_si512(_mm512_maskz_mov_epi64((__mmask8)~vz,si),sign),asint,_mm512_mask_sub_epi64(V,kneg,Z,V));
  __m512i rr0=_mm512_or_si512(_mm512_or_si512(p,_mm512_set1_epi64(7LL<<56)),_mm512_maskz_mov_epi64((__mmask8)~asint,_mm512_set1_epi64(2LL<<48)));
  __m512i rp=_mm512_maskz_loadu_epi64(live,(const void*)R);
  _mm512_mask_i64scatter_epi64(0,good,rp,rr0,1); _mm512_mask_i64scatter_epi64((void*)8,good,rp,val,1);
  #undef DOTM
  #undef NOND
  #undef LOWB
  #undef CV
  return live&~good;
}
