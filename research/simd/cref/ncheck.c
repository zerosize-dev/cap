#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
typedef struct { const void *ptr; size_t byte_len; } rs; typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr; typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
int main(int c,char**v){ void*h=dlopen(v[1],RTLD_NOW); fn_t f=(fn_t)dlsym(h,"fl"); FILE*fp=fopen(v[2],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
 size_t nw=(n>>3)+2; char*s=calloc(nw+64,8); if(fread(s,1,n,fp)){} static uint64_t st[2048]; size_t tw=2*n+2; int64_t*t=calloc(tw,8);
 rs a={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8}; rr r=f(&a,&b,&d,n); long nn=0,bad=0;
 for(int64_t i=0;i<(int64_t)r.bits;i+=2){ if(((uint64_t)t[i]>>56)!=7) continue; nn++; int64_t p=t[i]&((1LL<<48)-1); int isd=(t[i]>>48)&3;
   char*e; long long iv; double dv; int ok;
   errno=0; iv=strtoll(s+p,&e,10); int intlike = (*e!='.'&&*e!='e'&&*e!='E');
   if(isd){ dv=strtod(s+p,0); ok=memcmp(&dv,&t[i+1],8)==0; } else ok = intlike && t[i+1]==iv;
   if(!ok && bad++<5) printf("MISMATCH p=%ld %.25s tape=%016llx isd=%d\n",(long)p,s+p,(unsigned long long)t[i+1],isd); }
 printf("%s status=%lld numbers=%ld bad=%ld\n", strrchr(v[2],'/')+1,(long long)r.bits,nn,bad); }
