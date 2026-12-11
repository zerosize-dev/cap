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
