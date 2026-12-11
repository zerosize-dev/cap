// Compress/expand long-number lane.  Two numbers per zmm (32-byte halves).  vpcompressb keeps only the digit bytes
// of each token (dropping the dot), vpexpandb drops them into the top of a 24-byte field per number, so every number
// is right-aligned with leading zeros free; one maddubs/madd/mul chain gives three 8-digit groups per number.
// Phase 2 (8 lanes): V = (q0*1e8+q1)*1e8+q2 and the double-double product with 10^-nf.
#include "ddtab32.h"
static inline int numcx(const uint8_t *s, const int64_t *P, int64_t *const *R, int n){
  uint64_t Q[NB*4] __attribute__((aligned(64))); int64_t NF[NB+8] __attribute__((aligned(64))); uint8_t ng[NB+8], bk[NB+8]; int anybad=0;
  const __m512i C0=_mm512_set1_epi8('0'), C10=_mm512_set1_epi8(10), CD=_mm512_set1_epi8('.');
  const __m512i K1=_mm512_set1_epi16(0x010A), K2=_mm512_set1_epi32(0x00010064), K4=_mm512_set1_epi64(10000);
  for(int k=0;k<n;k+=2){
    int64_t pa=P[k], pb= k+1<n ? P[k+1] : P[k];
    int na=s[pa]=='-', nb_=s[pb]=='-'; const uint8_t *qa=s+pa+na, *qb=s+pb+nb_;
    __m512i x=_mm512_inserti64x4(_mm512_castsi256_si512(_mm256_loadu_si256((const __m256i*)qa)),_mm256_loadu_si256((const __m256i*)qb),1);
    __m512i t=_mm512_sub_epi8(x,C0);
    uint64_t m=_mm512_cmplt_epu8_mask(t,C10), d=_mm512_cmpeq_epi8_mask(x,CD);
    uint64_t keep=0, exp_=0;
    for(int h=0;h<2;h++){
      uint32_t mh=(uint32_t)(m>>(32*h)), dh=(uint32_t)(d>>(32*h)); const uint8_t *q= h? qb:qa;
      int end=__builtin_ctz(~(mh|dh)|0u) ; // 32 if all (tzcnt of 0 -> use |)
      end = (mh|dh)==0xFFFFFFFFu ? 32 : end;
      uint32_t lm = end>=32 ? 0xFFFFFFFFu : ((1u<<end)-1);
      uint32_t dk=dh&lm, kp=mh&lm; int hasd=dk!=0, dp=hasd? __builtin_ctz(dk) : end, D=__builtin_popcount(kp);
      unsigned term=q[end];
      int b = (end>=32) | (__builtin_popcount(dk)>1) | (dp<1) | (hasd & (dp>=end-1)) | ((dp>1)&(q[0]=='0')) | !delim(term) | (D>24);
      D = D>24 ? 24 : D;
      keep |= (uint64_t)kp<<(32*h); exp_ |= (uint64_t)((0xFFFFFFu ^ ((1u<<(24-D))-1)))<<(32*h);
      int kk=k+h; NF[kk]= hasd ? end-dp-1 : 0; bk[kk]=b; ng[kk]= h? nb_:na; if(kk<n) anybad|=b; }
    __m512i y=_mm512_maskz_expand_epi8(exp_,_mm512_maskz_compress_epi8(keep,t));
    // bytes are little-endian: most significant digit at the lowest address of each qword -> swap pair order
    __m512i xx=_mm512_madd_epi16(_mm512_maddubs_epi16(y,K1),K2);
    __m512i g=_mm512_add_epi64(_mm512_mul_epu32(xx,K4),_mm512_srli_epi64(xx,32));
    _mm512_store_si512(Q+4*k,g); }
  // phase 2
  uint64_t out[NB+8] __attribute__((aligned(64))); uint8_t ok[NB+8];
  { const __m512d H0=_mm512_loadu_pd(PH),H1=_mm512_loadu_pd(PH+8),H2=_mm512_loadu_pd(PH+16),H3=_mm512_loadu_pd(PH+24);
    const __m512d L0=_mm512_loadu_pd(PL),L1=_mm512_loadu_pd(PL+8),L2=_mm512_loadu_pd(PL+16),L3=_mm512_loadu_pd(PL+24);
    const __m512i I0=_mm512_setr_epi64(0,4,8,12,0,4,8,12), I1=_mm512_setr_epi64(1,5,9,13,1,5,9,13), I2=_mm512_setr_epi64(2,6,10,14,2,6,10,14);
    int n8=(n+7)&~7; for(int k=n;k<n8;k++) NF[k]=0;
    for(int j=0;j<n8;j+=8){
      __m512i A=_mm512_load_si512(Q+4*j), B=_mm512_load_si512(Q+4*j+8), C=_mm512_load_si512(Q+4*j+16), Dd=_mm512_load_si512(Q+4*j+24);
      __m512i q0;
      q0=_mm512_inserti64x4(_mm512_permutex2var_epi64(A,I0,B),_mm512_castsi512_si256(_mm512_permutex2var_epi64(C,I0,Dd)),1);
      __m512i q1=_mm512_inserti64x4(_mm512_permutex2var_epi64(A,I1,B),_mm512_castsi512_si256(_mm512_permutex2var_epi64(C,I1,Dd)),1);
      __m512i q2=_mm512_inserti64x4(_mm512_permutex2var_epi64(A,I2,B),_mm512_castsi512_si256(_mm512_permutex2var_epi64(C,I2,Dd)),1);
      __m512i nf=_mm512_load_si512(NF+j);
      __mmask8 isf=_mm512_test_epi64_mask(nf,nf);
      __m512i V=_mm512_add_epi64(_mm512_mullo_epi64(_mm512_add_epi64(_mm512_mul_epu32(q0,_mm512_set1_epi64(100000000)),q1),_mm512_set1_epi64(100000000)),q2);
      __mmask8 small=_mm512_cmplt_epu64_mask(q0,_mm512_set1_epi64(1000));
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
      __mmask8 good = small & (~isf | fok);
      _mm512_store_si512(out+j,_mm512_mask_mov_epi64(_mm512_maskz_mov_epi64((__mmask8)~vz,si),(__mmask8)~isf,V));
      _mm_storel_epi64((__m128i*)(ok+j),_mm_movm_epi8(good)); } }
  for(int k=0;k<n;k++){ int64_t *r=R[k]; int64_t p=P[k]; uint64_t V=out[k];
    if(__builtin_expect(!ok[k] | (anybad&bk[k]),0)){ int e=numslow(s,p,r); if(e) return e; continue; }
    if(!NF[k]){ if(__builtin_expect(V>(uint64_t)INT64_MAX+ng[k],0)){ int e=numslow(s,p,r); if(e) return e; continue; }
      r[0]=(7LL<<56)|p; r[1]=ng[k]?-(int64_t)V:(int64_t)V; if(!V&&ng[k]){r[0]|=2LL<<48; r[1]=1LL<<63;} continue; }
    r[0]=(7LL<<56)|(2LL<<48)|p; r[1]=V|((uint64_t)ng[k]<<63); }
  return 0;
}
