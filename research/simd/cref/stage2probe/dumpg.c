#include <dlfcn.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
typedef struct { const void *ptr; size_t byte_len; } rs; typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr; typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
int main(int c,char**v){ FILE*fp=fopen(v[1],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
 size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); fread(s,1,n,fp); static uint64_t st[1<<16]; size_t tw=2*n+2; uint64_t*t=calloc(tw,8);
 rs A={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8}; void*h=dlopen(v[2],RTLD_NOW); fn_t F=(fn_t)dlsym(h,"fl"); uint64_t *G=(uint64_t*)dlsym(h,"GBUF");
 rr r=F(&A,&b,&d,n); long nb=(n-1)/64+1; FILE*o=fopen(v[3],"wb"); fwrite(&nb,8,1,o); fwrite(G,8,nb,o); fwrite(G+(1<<18),8,nb,o); fwrite(G+(2<<18),8,nb,o); fclose(o); printf("status %d nb %ld\n",r.status,nb); }
