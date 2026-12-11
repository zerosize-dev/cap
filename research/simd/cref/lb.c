#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <x86intrin.h>
#define fl fl_unused
#include SRC
#undef fl
int main(int argc,char**argv){
  FILE*f=fopen(argv[1],"rb"); fseek(f,0,2); long L=ftell(f); fseek(f,0,0); uint8_t*s=aligned_alloc(64,L+128); fread(s,1,L,f); memset(s+L,0,128); fclose(f);
  f=fopen(argv[2],"rb"); fseek(f,0,2); long nb=ftell(f)/8; fseek(f,0,0); int64_t*P=malloc((nb+8)*8); fread(P,8,nb,f); fclose(f); nb&=~7L;
  int64_t *tp=aligned_alloc(64,(2*nb+64)*8); int64_t **R=malloc(nb*8); for(long i=0;i<nb;i++) R[i]=tp+2*i;
  unsigned long best=~0UL; long fails=0;
  for(int rep=0;rep<15;rep++){ unsigned long t0=__rdtsc(); fails=0;
    for(long i=0;i<nb;i+=8) fails+=__builtin_popcount(FN(s,P+i,R+i,0xFF));
    unsigned long t1=__rdtsc()-t0; if(t1<best) best=t1; }
  printf("%s: %.1f c/n, %ld fails\n",argv[1],(double)best/nb,fails);
}
