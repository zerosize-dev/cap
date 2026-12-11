// AVX2 emulation of the few AVX-512 intrinsics used, so valgrind can run the probes.
#include <immintrin.h>
#include <stdint.h>
typedef struct { __m256i a, b; } v512;
#define __m512i v512
static inline v512 E_load(const void *p){ v512 r={_mm256_loadu_si256((const void*)p),_mm256_loadu_si256((const void*)((const char*)p+32))}; return r; }
static inline v512 E_set1(char c){ v512 r={_mm256_set1_epi8(c),_mm256_set1_epi8(c)}; return r; }
static inline v512 E_and(v512 x, v512 y){ v512 r={_mm256_and_si256(x.a,y.a),_mm256_and_si256(x.b,y.b)}; return r; }
static inline v512 E_sub(v512 x, v512 y){ v512 r={_mm256_sub_epi8(x.a,y.a),_mm256_sub_epi8(x.b,y.b)}; return r; }
static inline v512 E_srli16(v512 x, int k){ v512 r={_mm256_srli_epi16(x.a,k),_mm256_srli_epi16(x.b,k)}; return r; }
static inline v512 E_shuf(v512 t, v512 i){ v512 r={_mm256_shuffle_epi8(t.a,i.a),_mm256_shuffle_epi8(t.b,i.b)}; return r; }
static inline v512 E_bc(__m128i x){ v512 r={_mm256_broadcastsi128_si256(x),_mm256_broadcastsi128_si256(x)}; return r; }
static inline uint64_t E_mm(__m256i a, __m256i b){ return (uint32_t)_mm256_movemask_epi8(a) | ((uint64_t)(uint32_t)_mm256_movemask_epi8(b)<<32); }
static inline uint64_t E_eq(v512 x, v512 y){ return E_mm(_mm256_cmpeq_epi8(x.a,y.a),_mm256_cmpeq_epi8(x.b,y.b)); }
static inline uint64_t E_ltu(v512 x, v512 y){ __m256i ma=_mm256_cmpeq_epi8(_mm256_max_epu8(x.a,y.a),x.a), mb=_mm256_cmpeq_epi8(_mm256_max_epu8(x.b,y.b),x.b); return ~E_mm(ma,mb); }
static inline uint64_t E_test(v512 x, v512 y){ __m256i z=_mm256_setzero_si256(); return ~E_mm(_mm256_cmpeq_epi8(_mm256_and_si256(x.a,y.a),z),_mm256_cmpeq_epi8(_mm256_and_si256(x.b,y.b),z)); }
#define _mm512_loadu_si512 E_load
#define _mm512_set1_epi8 E_set1
#define _mm512_and_si512 E_and
#define _mm512_sub_epi8 E_sub
#define _mm512_srli_epi16 E_srli16
#define _mm512_shuffle_epi8 E_shuf
#define _mm512_broadcast_i32x4 E_bc
#define _mm512_cmpeq_epi8_mask E_eq
#define _mm512_cmplt_epu8_mask E_ltu
#define _mm512_test_epi8_mask E_test
// number-conversion ops (s20+)
#define E2(name,op) static inline v512 name(v512 x, v512 y){ v512 r={op(x.a,y.a),op(x.b,y.b)}; return r; }
E2(E_maddubs,_mm256_maddubs_epi16) E2(E_madd,_mm256_madd_epi16) E2(E_mulu32,_mm256_mul_epu32) E2(E_add64,_mm256_add_epi64)
static inline v512 E_srli64(v512 x,int k){ v512 r={_mm256_srli_epi64(x.a,k),_mm256_srli_epi64(x.b,k)}; return r; }
static inline v512 E_s16(short c){ v512 r={_mm256_set1_epi16(c),_mm256_set1_epi16(c)}; return r; }
static inline v512 E_s32(int c){ v512 r={_mm256_set1_epi32(c),_mm256_set1_epi32(c)}; return r; }
static inline v512 E_s64(long long c){ v512 r={_mm256_set1_epi64x(c),_mm256_set1_epi64x(c)}; return r; }
static inline void E_store(void *p, v512 x){ _mm256_storeu_si256((__m256i*)p,x.a); _mm256_storeu_si256((__m256i*)((char*)p+32),x.b); }
static inline v512 E_mullo64(v512 x, v512 y){ uint64_t a[8],b[8]; E_store(a,x); E_store(b,y); for(int i=0;i<8;i++) a[i]*=b[i]; return E_load(a); }
#define _mm512_maddubs_epi16 E_maddubs
#define _mm512_madd_epi16 E_madd
#define _mm512_mul_epu32 E_mulu32
#define _mm512_add_epi64 E_add64
#define _mm512_srli_epi64 E_srli64
#define _mm512_set1_epi16 E_s16
#define _mm512_set1_epi32 E_s32
#define _mm512_set1_epi64 E_s64
#define _mm512_load_si512 E_load
#define _mm512_store_si512 E_store
#define _mm512_storeu_si512 E_store
#define _mm512_mullo_epi64 E_mullo64
