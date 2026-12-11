#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <x86intrin.h>
int main(int argc,char**argv){
  FILE*f=fopen(argv[1],"rb"); fseek(f,0,2); long L=ftell(f); fseek(f,0,0); uint8_t*s=aligned_alloc(64,L+128); fread(s,1,L,f); memset(s+L,0,128); fclose(f);
  f=fopen(argv[2],"rb"); fseek(f,0,2); long nb=ftell(f)/8; fseek(f,0,0); int64_t*P=malloc(nb*8); fread(P,8,nb,f); fclose(f);
  int64_t *tp=aligned_alloc(64,(2*nb+64)*8); int64_t **R=malloc(nb*8); for(long i=0;i<nb;i++) R[i]=tp+2*i;
  unsigned long best=~0UL;
  for(int rep=0;rep<15;rep++){ unsigned long t0=__rdtsc();
    for(long i=0;i<nb;i++){ uint64_t w; memcpy(&w,s+P[i],8); uint64_t w2; memcpy(&w2,s+P[i]+16,8); R[i][0]=w^w2; R[i][1]=P[i]; }
    unsigned long t1=__rdtsc()-t0; if(t1<best) best=t1; }
  printf("%s: %.1f cycles/number floor\n",argv[1],(double)best/nb);
}
