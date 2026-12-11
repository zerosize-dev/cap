#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <immintrin.h>
#include <x86intrin.h>
static inline int delim(unsigned c){ const uint64_t LO=(1ULL<<0)|(1ULL<<9)|(1ULL<<10)|(1ULL<<13)|(1ULL<<32)|(1ULL<<44), HI=(1ULL<<29)|(1ULL<<61);
  uint64_t m = LO ^ ((LO^HI) & (0-(uint64_t)((c>>6)&1))); return (int)((m>>(c&63)) & 1) & (c<128); }
#include "sint.h"
int main(int argc,char**argv){
  FILE*f=fopen(argv[1],"rb"); fseek(f,0,2); long L=ftell(f); fseek(f,0,0); uint8_t*s=aligned_alloc(64,L+128); fread(s,1,L,f); memset(s+L,0,128); fclose(f);
  f=fopen(argv[2],"rb"); fseek(f,0,2); long nb=ftell(f)/8; fseek(f,0,0); int64_t*P=malloc(nb*8); fread(P,8,nb,f); fclose(f);
  int64_t *tp=aligned_alloc(64,(2*nb+64)*8); shuf16_mk();
  unsigned long best=~0UL; long fails=0;
  for(int rep=0;rep<15;rep++){ fails=0; unsigned long t0=__rdtsc();
    for(long i=0;i<nb;i++) { __asm__ volatile("":::"memory"); fails+=sint(s,P[i],tp+2*i); }
    unsigned long t1=__rdtsc()-t0; if(t1<best) best=t1; }
  printf("%ld numbers, fails %ld, %.1f cycles/number\n",nb,fails,(double)best/nb);
}
