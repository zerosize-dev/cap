#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { const void *ptr; size_t byte_len; } rs; typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr; typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
int main(int c,char**v){ void*h=dlopen(v[1],RTLD_NOW); fn_t f=(fn_t)dlsym(h,"fl"); long*ns=dlsym(h,"NSLOW"); for(int a=2;a<c;a++){ FILE*fp=fopen(v[a],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
 size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); if(fread(s,1,n,fp)){} static uint64_t st[2048]; size_t tw=2*n+2; uint64_t*t=calloc(tw,8);
 rs A={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8}; *ns=0; f(&A,&b,&d,n); printf("%s slow=%ld\n",v[a],*ns);} }
