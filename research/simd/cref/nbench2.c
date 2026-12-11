#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <x86intrin.h>
#define fl fl_unused
#include "s42w.c"
#undef fl
int main(int argc,char**argv){
  FILE*f=fopen(argv[1],"rb"); fseek(f,0,2); long L=ftell(f); fseek(f,0,0); uint8_t*s=aligned_alloc(64,L+128); fread(s,1,L,f); memset(s+L,0,128); fclose(f);
  f=fopen(argv[2],"rb"); fseek(f,0,2); long nb=ftell(f)/8; fseek(f,0,0); int64_t*P=malloc(nb*8+64*8); fread(P,8,nb,f); fclose(f);
  int64_t *tp=aligned_alloc(64,(2*nb+64)*8); int64_t **R=malloc(nb*8+64*8); for(long i=0;i<nb;i++) R[i]=tp+2*i;
  uint64_t *W0=aligned_alloc(64,nb*8+512), *W1=aligned_alloc(64,nb*8+512);
  unsigned long b1=~0UL,b2=~0UL,b3=~0UL;
  for(int rep=0;rep<15;rep++){
    unsigned long t0=__rdtsc();
    for(long i=0;i<nb;i+=8){ int m=nb-i; __mmask8 live=m>=8?0xFF:((1u<<m)-1); short8(s,P+i,R+i,live); }
    unsigned long t1=__rdtsc();
    for(long i=0;i<nb;i++){ W0[i]=rd(s+P[i]); W1[i]=rd(s+P[i]+8); }   // collection (would be in the event loop)
    unsigned long t2=__rdtsc();
    for(long i=0;i<nb;i+=8){ int m=nb-i; __mmask8 live=m>=8?0xFF:((1u<<m)-1); short8w(s,P+i,R+i,live,W0+i,W1+i); }
    unsigned long t3=__rdtsc();
    if(t1-t0<b1)b1=t1-t0; if(t2-t1<b2)b2=t2-t1; if(t3-t2<b3)b3=t3-t2; }
  printf("%s: short8 %.1f  collect %.1f  short8w %.1f cycles/number\n",argv[1],(double)b1/nb,(double)b2/nb,(double)b3/nb);
}
