#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <x86intrin.h>
typedef struct { const void *ptr; size_t byte_len; } rs; typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr; typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
int main(int c,char**v){ void*h=dlopen(v[1],RTLD_NOW); fn_t f=(fn_t)dlsym(h,"fl"); uint64_t*T=dlsym(h,"TSC"),*NC=dlsym(h,"NCALL"),*NN=dlsym(h,"NNUM");
 for(int a=2;a<c;a++){ FILE*fp=fopen(v[a],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
 size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); if(fread(s,1,n,fp)){} static uint64_t st[2048]; size_t tw=2*n+2; uint64_t*t=calloc(tw,8);
 rs A={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8}; for(int i=0;i<50;i++) f(&A,&b,&d,n); *T=*NC=*NN=0; uint64_t t0=__rdtsc(); for(int i=0;i<200;i++) f(&A,&b,&d,n); uint64_t tot=__rdtsc()-t0;
 printf("%s: total %.0f cyc/parse, numbatch %.0f cyc (%.1f%%), %.1f cyc/number, %.1f numbers/call\n",v[a],tot/200.0,*T/200.0,100.0**T/tot,(double)*T/ *NN,(double)*NN/ *NC);} }
