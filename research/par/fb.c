#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { const void *ptr; size_t n; } rs;
typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f)(const rs*, rsm*, rsm*, int64_t, int64_t, int64_t);
typedef rr (*g)(const rs*, rsm*, rsm*, int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int argc,char**argv){
  void*h=dlopen(argv[1],RTLD_NOW); f fn=dlsym(h,"frag_dbg"); g cp=dlsym(h,"cap_parse");
  FILE*ff=fopen(argv[2],"rb"); fseek(ff,0,SEEK_END); long n=ftell(ff); rewind(ff);
  uint64_t*s=calloc((n>>3)+4,8); fread(s,1,n,ff); uint64_t*st=calloc(2048,8),*t=calloc(2*n+4096,8);
  double frac=atof(argv[3]); rs a={s,((n>>3)+2)*8}; rsm b={st,2048*8},c={t,(2*n+4096)*8};
  long stop=(long)(n*frac);
  for(int k=0;k<3;k++){ double t0=now(); int it=0; rr r; while(now()-t0<0.5){ r=fn(&a,&b,&c,n,stop,0); it++; } double dt=(now()-t0)/it;
   printf("frag stop=%ld: %.1f us  (consumed pos %lld, %.3f GB/s of consumed)\n",stop,dt*1e6,(long long)r.bits,r.bits/dt/1e9);}
  for(int k=0;k<2;k++){ double t0=now(); int it=0; while(now()-t0<0.5){ cp(&a,&b,&c,n); it++; } double dt=(now()-t0)/it; printf("cap_parse full: %.1f us %.3f GB/s\n",dt*1e6,n/dt/1e9);}
}
