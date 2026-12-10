#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f3)(int64_t,int64_t,int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int cmpd(const void*a,const void*b){double x=*(double*)a,y=*(double*)b;return x<y?-1:x>y;}
int main(int argc,char**argv){
  setvbuf(stdout,0,_IONBF,0);
  void*h=dlopen(argv[1],RTLD_NOW); long nb=atol(argv[2])&~63L;
  uint8_t*in=aligned_alloc(4096,nb), *out=aligned_alloc(4096,nb); for(long i=0;i<nb;i++)in[i]=i*31; memset(out,0,nb);
  double v[25];
  { double t0=now(); for(int i=0;i<25;i++){ memcpy(out,in,nb); v[i]=now()-t0; t0=now(); } qsort(v,25,8,cmpd);
    printf("plain C memcpy %ld B (warm dst): %.1f us (%.1f GB/s)\n",nb,v[12]*1e6,nb/v[12]/1e9); }
  for(int n=1;n<=4;n++){ char nm[16]; sprintf(nm,"t_copy%d",n); f3 f=dlsym(h,nm); rr r;
    for(int i=0;i<25;i++){ memset(out,0,nb); double t0=now(); r=f((int64_t)in,(int64_t)out,nb); v[i]=now()-t0; }
    qsort(v,25,8,cmpd); printf("workers=%d  copy-in+copy-out %ld B: median %.1f us  ok=%d st=%d\n",n,nb,v[12]*1e6,memcmp(in,out,nb)==0,r.status); }
}
