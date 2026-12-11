#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { const void *ptr; size_t byte_len; } rs; typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr; typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
int main(int c,char**v){ FILE*fp=fopen(v[1],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
 size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); if(fread(s,1,n,fp)){} static uint64_t st[1<<16]; size_t tw=2*n+2; uint64_t*t=calloc(tw,8);
 rs A={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8};
 for(int i=2;i<c;i++){ void*h=dlopen(v[i],RTLD_NOW); fn_t f=(fn_t)dlsym(h,"fl"); uint64_t*a=dlsym(h,"TS1"),*e=dlsym(h,"TEV");
   for(int j=0;j<10;j++) f(&A,&b,&d,n); *a=*e=0; for(int j=0;j<20;j++) f(&A,&b,&d,n); printf("%s stage1 %.0f evloop %.0f per call\n",v[i],*a/20.0,*e/20.0); } }
