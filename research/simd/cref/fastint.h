// inline fast path: integer of 1..8 digits (optional '-') followed by a JSON delimiter. 1 = written.
static inline __attribute__((always_inline)) int fastint(const uint8_t *s, int64_t p, int64_t *r){
  int neg=s[p]=='-'; uint64_t w=rd(s+p+neg), t=w^0x3030303030303030ULL, nd=nondig(t);
  if(__builtin_expect(!nd,0)) return 0;                 // 8+ digits: batch path
  int len=__builtin_ctzll(nd)>>3; unsigned term=(w>>(8*len))&255;
  if(__builtin_expect(!len | !delim(term) | ((len>1)&((w&255)=='0')),0)) return 0;   // '.', 'e', bad: batch/slow path decides
  uint64_t v=t<<(64-8*len);
  v=((v&0x0F0F0F0F0F0F0F0FULL)*2561)>>8; v=((v&0x00FF00FF00FF00FFULL)*6553601)>>16; v=((v&0x0000FFFF0000FFFFULL)*42949672960001ULL)>>32;
  r[0]=(7LL<<56)|p; r[1]= neg ? -(int64_t)v : (int64_t)v;
  if(__builtin_expect(neg&(v==0),0)){ r[0]|=2LL<<48; r[1]=(int64_t)(1ULL<<63); }
  return 1; }
