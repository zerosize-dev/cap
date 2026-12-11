// fragbench lib file secs : single-thread GB/s of cap_parse (func 12) vs frag_dbg(len, stop=len+8, spos=0) (func 17, the per-worker fragment parser) on a whole document
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { const void *ptr; size_t n; } rs;
typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f0)(const rs*, rsm*, rsm*, int64_t);
typedef rr (*f1)(const rs*, rsm*, rsm*, int64_t, int64_t, int64_t);
static double now(){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int cmpd(const void*a,const void*b){double x=*(double*)a,y=*(double*)b;return x<y?-1:x>y;}
int main(int argc,char**argv){
  void*h=dlopen(argv[1],RTLD_NOW); f0 seq=dlsym(h,"cap_parse"); f1 fr=dlsym(h,"frag_dbg");
  FILE*fp=fopen(argv[2],"rb"); fseek(fp,0,SEEK_END); long n=ftell(fp); rewind(fp);
  size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+8,8); fread(s,1,n,fp); fclose(fp);
  uint64_t*st=calloc(2048,8); size_t tw=2*(size_t)n+2+4096; uint64_t*t=malloc(tw*8); memset(t,1,tw*8);
  rs a={s,nw*8}; rsm b={st,2048*8}, d={t,tw*8}; double secs=atof(argv[3]);
  for(int which=0;which<2;which++){
    double r[200]; int k=0; double t0=now();
    while((now()-t0<secs)&&k<200){ double s0=now(); for(int i=0;i<20;i++){ if(which==0) seq(&a,&b,&d,n); else fr(&a,&b,&d,n,n+8,0);} r[k++]=n*20/(now()-s0)/1e9; }
    qsort(r,k,sizeof(double),cmpd); printf("%s %.3f GB/s  ", which?"frag":"seq", r[k/2]);
  }
  printf("\n"); return 0; }
