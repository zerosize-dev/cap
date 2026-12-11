// Scalar SWAR integer: up to 15 digits. Branch-free: always writes both tape words; returns 1 if the
// number must be redone by the general path (which then overwrites them).
static uint8_t SHUF16[17][16] __attribute__((aligned(16))); static int shuf16_init=0;
static void shuf16_mk(void){ for(int L=0;L<=16;L++) for(int j=0;j<16;j++){ int src=j-(16-L); SHUF16[L][j]= src>=0 ? (uint8_t)src : 0x80; } shuf16_init=1; }
static inline int sint(const uint8_t *s, int64_t p, int64_t *r){
  unsigned c0=s[p]; int neg = c0=='-'; const uint8_t *q=s+p+neg;
  __m128i d=_mm_sub_epi8(_mm_loadu_si128((const __m128i*)q),_mm_set1_epi8('0'));
  unsigned nd=_mm_cmpgt_epu8_mask(d,_mm_set1_epi8(9));
  unsigned len=__builtin_ctz(nd|0x10000);
  unsigned d0=(unsigned)_mm_cvtsi128_si32(d)&255;
  int bad = ((len-1)>14u) | ((len>1)&(d0==0)) | !delim(q[len]);
  __m128i a=_mm_shuffle_epi8(d,_mm_load_si128((const __m128i*)SHUF16[len]));
  __m128i t2=_mm_madd_epi16(_mm_maddubs_epi16(a,_mm_set1_epi16(0x010A)),_mm_set1_epi32(0x00010064));
  __m128i t4=_mm_madd_epi16(_mm_packus_epi32(t2,t2),_mm_set1_epi32(0x00012710));
  uint64_t x=(uint64_t)_mm_cvtsi128_si64(t4); int64_t V=(int64_t)((x&0xFFFFFFFFu)*100000000ULL+(x>>32));
  bad |= neg & (V==0);
  r[0]=(7LL<<56)|p; r[1]= neg ? -V : V; return bad;
}
