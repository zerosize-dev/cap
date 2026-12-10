#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
int main(int argc,char**argv){ void*h=dlopen(argv[1],RTLD_NOW); fn_t f=dlsym(h,"cap_parse");
 FILE*fp=fopen(argv[2],"rb");fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);
 size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); fread(s,1,n,fp);
 static uint64_t st[2048]; size_t tw=2*(size_t)n+2; uint64_t*t=malloc(tw*8);
 rs a={s,nw*8}; rsm b={st,sizeof st},d={t,tw*8}; rr r=f(&a,&b,&d,n); printf("%lld\n",(long long)r.bits); return 0;}
