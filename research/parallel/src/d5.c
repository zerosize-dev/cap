// usage: d5 libpar_full.so libcap.so file.json
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { const void *ptr; size_t n; } rs; typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*fp)(const rs*,rsm*,rsm*,int64_t);
typedef rr (*f2)(int64_t,int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int cmpd(const void*a,const void*b){double x=*(double*)a,y=*(double*)b;return x<y?-1:x>y;}
int main(int argc,char**argv){
  setvbuf(stdout,0,_IONBF,0);
  void*h=dlopen(argv[1],RTLD_NOW); if(!h){puts(dlerror());return 1;}
  FILE*fp_=fopen(argv[2],"rb"); fseek(fp_,0,SEEK_END); long n=ftell(fp_); rewind(fp_);
  size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); fread(s,1,n,fp_); fclose(fp_);
  static uint64_t st[2048]; size_t tw=2*(size_t)n+2; uint64_t*t=malloc(tw*8); memset(t,0,tw*8);
  rs a={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8};
  fp f=dlsym(h,"cap_parse"); rr r=f(&a,&b,&d,n); long words=r.bits;
  double best=1e9; double v[30];
  for(int i=0;i<30;i++){double t0=now(); f(&a,&b,&d,n); v[i]=now()-t0;} qsort(v,30,8,cmpd);
  printf("%s %ld B tapewords=%ld\nserial cap_parse (caller buffers): %.1f us = %.3f GB/s\n",argv[2],n,words,v[15]*1e6,n/v[15]/1e9);
  for(int k=1;k<=4;k++){ char nm[32]; sprintf(nm,"par_full%d",k); f2 g=dlsym(h,nm);
    rr q=g((int64_t)s,n); for(int i=0;i<30;i++){double t0=now(); q=g((int64_t)s,n); v[i]=now()-t0;} qsort(v,30,8,cmpd);
    printf("par_full%d (every worker parses the WHOLE doc): median %.1f us  status=%d result=%ld (expect %ld)\n",k,v[15]*1e6,q.status,(long)q.bits,words*k);
  }
}
