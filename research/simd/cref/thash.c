#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { const void *ptr; size_t byte_len; } rs; typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr; typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
int main(int c,char**v){ void*h=dlopen(v[1],RTLD_NOW); fn_t f=(fn_t)dlsym(h,v[2]); FILE*fp=fopen(v[3],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
 size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); fread(s,1,n,fp); static uint64_t st[2048]; size_t tw=2*n+2; uint64_t*t=calloc(tw,8);
 rs a={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8}; rr r=f(&a,&b,&d,n); uint64_t H=1469598103934665603ULL; for(int64_t i=0;i<(int64_t)r.bits&&i<(int64_t)tw;i++){H^=t[i];H*=1099511628211ULL;}
 printf("%lld %016llx\n",(long long)r.bits,(unsigned long long)H); }
