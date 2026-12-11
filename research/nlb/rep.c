// rep base.so par.so N files... : repeat cap_parse_par N times per file (default knob), compare with cap_parse each time
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t n; } rs;
typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f0)(const rs*, rsm*, rsm*, int64_t);
typedef rr (*f1)(const rs*, rsm*, rsm*, int64_t, int64_t, int64_t);
int main(int argc,char**argv){
  void*h0=dlopen(argv[1],RTLD_NOW),*h1=dlopen(argv[2],RTLD_NOW); f0 base=dlsym(h0,"cap_parse"); f1 par=dlsym(h1,"cap_parse_par");
  long N=atol(argv[3]); long bad=0,runs=0,fb=0;
  for(int ai=4;ai<argc;ai++){ FILE*fp=fopen(argv[ai],"rb"); fseek(fp,0,SEEK_END); long n=ftell(fp); rewind(fp);
    size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+8,8); fread(s,1,n,fp); fclose(fp);
    uint64_t*st0=calloc(2048,8),*st1=calloc(2048,8); size_t tw=2*(size_t)n+2; uint64_t*t0=malloc(tw*8+64),*t1=malloc((tw+2048)*8);
    rs a={s,nw*8}; rsm b0={st0,2048*8},b1={st1,2048*8},d0={t0,tw*8},d1={t1,(tw+2048)*8};
    memset(t0,0x5a,tw*8); rr r0=base(&a,&b0,&d0,n); long pf=0;
    for(long i=0;i<N;i++){ memset(t1,0xa5,(tw+2048)*8); rr r1=par(&a,&b1,&d1,n,(int64_t)s,(int64_t)t1); runs++;
      if(st1[2040]!=1)fb++;
      int x=r0.status!=r1.status||r0.bits!=r1.bits; if(!x&&(int64_t)r0.bits>0)x=memcmp(t0,t1,r0.bits*8)!=0; if(x){bad++; pf++;} }
    printf("%s runs=%ld bad=%ld\n",argv[ai],N,pf); fflush(stdout);
    free(s);free(st0);free(st1);free(t0);free(t1);}
  printf("TOTAL runs=%ld mismatches=%ld nonpar=%ld\n",runs,bad,fb); return bad!=0; }
