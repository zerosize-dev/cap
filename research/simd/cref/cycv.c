#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <x86intrin.h>
typedef struct { const void *ptr; size_t byte_len; } rs; typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr; typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
// usage: cyc file lib1 lib2 ...  -> min cycles per parse for each, interleaved 15 rounds
int main(int c,char**v){ FILE*fp=fopen(v[1],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
 size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); if(fread(s,1,n,fp)){} static uint64_t st[1<<16]; size_t tw=2*n+2; uint64_t*t=calloc(tw,8);
 rs A={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8}; int k=c-2; fn_t F[16]; double best[16];
 for(int i=0;i<k;i++){ void*h=dlopen(v[i+2],RTLD_NOW); F[i]=(fn_t)dlsym(h,"fl"); best[i]=1e18; }
 for(int r=0;r<15;r++) for(int i=0;i<k;i++){ for(int j=0;j<5;j++) F[i](&A,&b,&d,n); uint64_t t0=__rdtsc(); for(int j=0;j<40;j++) F[i](&A,&b,&d,n); double x=(__rdtsc()-t0)/40.0; if(x<best[i]) best[i]=x; }
 for(int i=0;i<k;i++) { rr q=F[i](&A,&b,&d,n); printf("%s %.0f (%.3f) st=%d bits=%lld\n",v[i+2],best[i],best[i]/best[0],q.status,(long long)q.bits);} }
