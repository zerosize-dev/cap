#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef struct { const void *ptr; size_t byte_len; } rs; typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr; typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
uint64_t*run(char*lib,char*file,long*nt){ void*h=dlopen(lib,RTLD_NOW|RTLD_LOCAL); fn_t f=(fn_t)dlsym(h,"fl"); FILE*fp=fopen(file,"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
 size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); if(fread(s,1,n,fp)){} static uint64_t st[2048]; size_t tw=2*n+2; uint64_t*t=calloc(tw,8);
 rs a={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8}; rr r=f(&a,&b,&d,n); *nt=r.bits; return t;}
int main(int c,char**v){ long n1,n2; uint64_t*a=run(v[1],v[3],&n1),*b=run(v[2],v[3],&n2); printf("%ld %ld\n",n1,n2); int k=0; for(long i=0;i<n1&&k<10;i++) if((a[i]>>56)==7 && (a[i]!=b[i]||a[i+1]!=b[i+1])){printf("%ld %016llx %016llx\n",i,(unsigned long long)a[i],(unsigned long long)b[i]);k++;} }
