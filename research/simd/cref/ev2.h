// Batch-level SIMD tape writer (prototype, whole-file two-phase, non-validating).
// 2a: per block, vpcompressb the event positions/chars and closing-quote positions into flat lists.
// 2b: 8 events per zmm: class by one vpermb LUT, word0 from a 16-entry qword table, strings paired with the
//     k-th closing quote by rank (compress/expand), both tape words stored contiguously (slot = 2*event).
// 2c: scalar loop over open/close events only; counts by the span identity
//     children = (j_close - j_open - 1) - sum over direct child containers of (their j_close - j_open).
static uint32_t EP[1<<22] __attribute__((aligned(64))), CQ[1<<22] __attribute__((aligned(64)));
static uint8_t ECL[(1<<22)+64] __attribute__((aligned(64)));
static uint32_t CE[1<<21];
static inline int64_t ev2(const uint8_t *s, int64_t L, const uint64_t *GEV, const uint64_t *GSC, int64_t nblk, int64_t *tp, int64_t *st, int64_t *QP, int64_t **QR, int *nqp, int64_t *err){
  static uint8_t CLT[128] __attribute__((aligned(64))); static int init=0;
  if(!init){ for(int i=0;i<128;i++) CLT[i]=0; CLT['"']=1; CLT['{']=2; CLT['[']=3; CLT['}']=4; CLT[']']=5; CLT['t']=6; CLT['f']=7; CLT['n']=8; init=1; }
  const __m512i CL0=_mm512_load_si512(CLT), CL1=_mm512_load_si512(CLT+64);
  const __m512i IOTA=_mm512_set_epi8(63,62,61,60,59,58,57,56,55,54,53,52,51,50,49,48,47,46,45,44,43,42,41,40,39,38,37,36,35,34,33,32,31,30,29,28,27,26,25,24,23,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1,0);
  int64_t ne=0, ncq=0;
  for(int64_t b=0;b<nblk;b++){ uint64_t ev=GEV[b], sc=GSC[b]; uint32_t off=(uint32_t)(b*64);
    if(ev){ __m512i w=_mm512_loadu_si512(s+off);
      __m512i pb=_mm512_maskz_compress_epi8(ev,IOTA), cb=_mm512_maskz_compress_epi8(ev,w);
      _mm512_storeu_si512(ECL+ne,_mm512_permutex2var_epi8(CL0,cb,CL1));
      int n=__builtin_popcountll(ev);
      __m512i o=_mm512_set1_epi32(off);
      _mm512_storeu_si512(EP+ne,_mm512_add_epi32(_mm512_cvtepu8_epi32(_mm512_castsi512_si128(pb)),o));
      if(__builtin_expect(n>16,0)){ uint8_t tmp[64]; _mm512_storeu_si512(tmp,pb); for(int g=16;g<n;g+=16) _mm512_storeu_si512(EP+ne+g,_mm512_add_epi32(_mm512_cvtepu8_epi32(_mm_loadu_si128((const __m128i*)(tmp+g))),o)); }
      ne+=n; }
    if(sc){ __m512i qb=_mm512_maskz_compress_epi8(sc,IOTA); int n=__builtin_popcountll(sc); __m512i o=_mm512_set1_epi32(off);
      _mm512_storeu_si512(CQ+ncq,_mm512_add_epi32(_mm512_cvtepu8_epi32(_mm512_castsi512_si128(qb)),o));
      if(__builtin_expect(n>16,0)){ uint8_t tmp[64]; _mm512_storeu_si512(tmp,qb); for(int g=16;g<n;g+=16) _mm512_storeu_si512(CQ+ncq+g,_mm512_add_epi32(_mm512_cvtepu8_epi32(_mm_loadu_si128((const __m128i*)(tmp+g))),o)); }
      ncq+=n; } }
  // 2b
  const __m512i W0=_mm512_setr_epi64(7LL<<56,6LL<<56,1LL<<56,3LL<<56,2LL<<56,4LL<<56,(8LL<<56)|1,8LL<<56), W1=_mm512_setr_epi64(9LL<<56,0,0,0,0,0,0,0);
  const __m512i I0=_mm512_setr_epi64(0,8,1,9,2,10,3,11), I1=_mm512_setr_epi64(4,12,5,13,6,14,7,15);
  int64_t sidx=0, nce=0; int nq=*nqp;
  for(int64_t j=0;j<ne;j+=8){ __mmask8 live= ne-j>=8 ? 0xFF : (__mmask8)((1u<<(ne-j))-1);
    __m512i pos=_mm512_maskz_cvtepu32_epi64(live,_mm256_loadu_si256((const __m256i*)(EP+j)));
    __m512i cls=_mm512_maskz_cvtepu8_epi64(live,_mm_loadl_epi64((const __m128i*)(ECL+j)));
    __mmask8 isq=_mm512_cmpeq_epi64_mask(cls,_mm512_set1_epi64(1))&live, isn=_mm512_cmpeq_epi64_mask(cls,_mm512_setzero_si512())&live;
    __mmask8 isc=_mm512_cmp_epu64_mask(_mm512_sub_epi64(cls,_mm512_set1_epi64(2)),_mm512_set1_epi64(4),_MM_CMPINT_LT)&live;
    int ns=__builtin_popcount(isq);
    __m512i sp=_mm512_maskz_compress_epi64(isq,pos);
    __m512i cq=_mm512_cvtepu32_epi64(_mm256_loadu_si256((const __m256i*)(CQ+sidx)));
    __m512i len=_mm512_maskz_expand_epi64(isq,_mm512_sub_epi64(_mm512_sub_epi64(cq,sp),_mm512_set1_epi64(1)));
    sidx+=ns;
    __m512i w0=_mm512_permutex2var_epi64(W0,cls,W1);
    w0=_mm512_mask_add_epi64(w0,isn|isq,w0,_mm512_mask_add_epi64(pos,isq,pos,_mm512_set1_epi64(1)));
    int64_t *T=tp+2*j;
    __m512i a=_mm512_permutex2var_epi64(w0,I0,len), bq=_mm512_permutex2var_epi64(w0,I1,len);
    if(live==0xFF){ _mm512_storeu_si512(T,a); _mm512_storeu_si512(T+8,bq); }
    else { _mm512_mask_storeu_epi64(T,(__mmask8)(live>=0x0F?0xFF:((1u<<(2*__builtin_popcount(live)))-1)),a); if(live>0x0F) _mm512_mask_storeu_epi64(T+8,(__mmask8)((1u<<(2*(__builtin_popcount(live)-4)))-1),bq); }
    if(isn){ __m512i ji=_mm512_add_epi64(_mm512_set1_epi64(j),_mm512_setr_epi64(0,1,2,3,4,5,6,7));
      _mm512_mask_compressstoreu_epi64(QP+nq,isn,pos);
      _mm512_mask_compressstoreu_epi64(QR+nq,isn,_mm512_add_epi64(_mm512_set1_epi64((int64_t)tp),_mm512_slli_epi64(ji,4)));
      nq+=__builtin_popcount(isn);
      if(nq>=NB){ int e=numbatch(s,QP,QR,NB); if(e){ *err=e; return -1; } nq-=NB; for(int k=0;k<nq;k++){ QP[k]=QP[NB+k]; QR[k]=QR[NB+k]; } } }
    if(isc){ __m512i ji=_mm512_add_epi32(_mm512_set1_epi32((int)j),_mm512_setr_epi32(0,1,2,3,4,5,6,7,0,0,0,0,0,0,0,0));
      _mm256_mask_compressstoreu_epi32(CE+nce,isc,_mm512_castsi512_si256(ji)); nce+=__builtin_popcount(isc); }
    __mmask8 isl=_mm512_cmpge_epu64_mask(cls,_mm512_set1_epi64(6))&live;
    while(isl){ int k=__builtin_ctz(isl); isl&=isl-1; int64_t p=EP[j+k]; int c=s[p];
      int okl = c=='t' ? ((rd(s+p)&0xFFFFFFFF)==0x65757274 && delim(s[p+4])) : c=='f' ? ((rd(s+p)&0xFFFFFFFFFFULL)==0x65736c6166ULL && delim(s[p+5])) : ((rd(s+p)&0xFFFFFFFF)==0x6c6c756e && delim(s[p+4]));
      if(!okl){ *err=-10; return -1; } }
  }
  *nqp=nq;
  // 2c: containers
  int64_t d=0, acc=0, jo=-1; int oc=0;
  for(int64_t x=0;x<nce;x++){ int64_t j=CE[x]; int c=ECL[j];
    if(c<=3){ st[d]=jo; st[d+1]=(acc<<3)|oc; d+=2; jo=j; oc=c; acc=0; continue; }
    if(__builtin_expect((d<=0) | (oc+2!=c),0)){ *err=-41; return -1; }
    int64_t span=j-jo, ch=span-1-acc;
    tp[2*jo]=((c==4?1LL:3LL)<<56)|(2*j); tp[2*jo+1]= c==4 ? ch>>1 : ch; tp[2*j]=((c==4?2LL:4LL)<<56)|(2*jo);
    d-=2; int64_t pk=st[d+1]; jo=st[d]; oc=pk&7; acc=(pk>>3)+span; }
  if(d){ *err=-42; return -1; }
  return 2*ne;
}
