#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { const void *ptr; size_t n; } rs; typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*fp)(const rs*,rsm*,rsm*,int64_t);
typedef rr (*f1)(int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int argc,char**argv){
  setvbuf(stdout,0,_IONBF,0);
  void*h=dlopen("out/libcap.so",RTLD_NOW); fp f=dlsym(h,"cap_parse");
  uint64_t src[8]={0}; memcpy(src,"[1,2]",5); static uint64_t st[2048]; uint64_t tape[64];
  rs a={src,64}; rsm b={st,sizeof st}, c={tape,sizeof tape};
  rr r=f(&a,&b,&c,5); printf("cap_parse([1,2]) status=%d bits=%llu\n",r.status,(unsigned long long)r.bits);
  long N=200000; double t0=now(); for(long i=0;i<N;i++) f(&a,&b,&c,5); printf("cap_parse tiny: %.2f us/call\n",(now()-t0)/N*1e6);
  void*h0=dlopen("out/libt0.so",RTLD_NOW); f1 g=dlsym(h0,"t_nop");
  for(int k=0;k<3;k++){t0=now(); for(long i=0;i<N;i++) g(i); printf("nop CAP_NONE: %.2f us/call\n",(now()-t0)/N*1e6);}
  void*h1=dlopen("out/libt1.so",RTLD_NOW); g=dlsym(h1,"t_nop");
  for(int k=0;k<3;k++){t0=now(); for(long i=0;i<N;i++) g(i); printf("nop TASK|DIVERGE: %.2f us/call\n",(now()-t0)/N*1e6);}
}
