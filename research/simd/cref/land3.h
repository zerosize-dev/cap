// Three 8-lane landings over the same whitespace W, one packed carry-lookahead.
// Groups of 9 bits (8 lanes + carry-out slot) at bit offsets 0, 9, 18.
static inline void land3(__m512i X0, __m512i X1, __m512i X2, __m512i W, unsigned *cin3, __m512i *L0, __m512i *L1, __m512i *L2){
  const __m512i ONE=_mm512_set1_epi64(1);
  __m512i S0=_mm512_add_epi64(_mm512_slli_epi64(X0,1),W), S1=_mm512_add_epi64(_mm512_slli_epi64(X1,1),W), S2=_mm512_add_epi64(_mm512_slli_epi64(X2,1),W);
  unsigned g0=_mm512_movepi64_mask(_mm512_or_si512(_mm512_ternarylogic_epi64(_mm512_slli_epi64(X0,1),W,S0,0xD4),X0));
  unsigned g1=_mm512_movepi64_mask(_mm512_or_si512(_mm512_ternarylogic_epi64(_mm512_slli_epi64(X1,1),W,S1,0xD4),X1));
  unsigned g2=_mm512_movepi64_mask(_mm512_or_si512(_mm512_ternarylogic_epi64(_mm512_slli_epi64(X2,1),W,S2,0xD4),X2));
  unsigned p=_mm512_movepi64_mask(_mm512_andnot_si512(_mm512_add_epi64(W,ONE),W));   // lane all whitespace
  uint64_t G=(uint64_t)g0|((uint64_t)g1<<9)|((uint64_t)g2<<18), P=((uint64_t)p|((uint64_t)p<<9)|((uint64_t)p<<18))&~G, A=G|P;
  uint64_t C=(A+G+*cin3)^A^G;
  *cin3=(unsigned)((C>>8)&((1u)|(1u<<9)|(1u<<18)));
  __m512i bc=_mm512_set1_epi64((long long)C);
  const __m512i I0=_mm512_setr_epi64(0,1,2,3,4,5,6,7), I1=_mm512_setr_epi64(9,10,11,12,13,14,15,16), I2=_mm512_setr_epi64(18,19,20,21,22,23,24,25);
  *L0=_mm512_andnot_si512(W,_mm512_add_epi64(S0,_mm512_and_si512(_mm512_srlv_epi64(bc,I0),ONE)));
  *L1=_mm512_andnot_si512(W,_mm512_add_epi64(S1,_mm512_and_si512(_mm512_srlv_epi64(bc,I1),ONE)));
  *L2=_mm512_andnot_si512(W,_mm512_add_epi64(S2,_mm512_and_si512(_mm512_srlv_epi64(bc,I2),ONE)));
}
