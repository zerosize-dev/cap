// mbf lib.so file reps name : ns per word, GB/s
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*fn_t)(const rs *, int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int cmpd(const void*a,const void*b){double x=*(double*)a,y=*(double*)b;return x<y?-1:x>y;}
int main(int c,char**v){
  void*h=dlopen(v[1],RTLD_NOW);if(!h){puts(dlerror());return 2;}fn_t f=dlsym(h,"m");
  FILE*fp=fopen(v[2],"rb");fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);
  long nw=(n>>3)+2;uint64_t*b=aligned_alloc(64,(nw+8)*8);for(long i=0;i<nw+8;i++)b[i]=0;fread(b,1,n,fp);
  if(nw>900000)nw=900000;
  rs s={b,(nw)*8}; int reps=atoi(v[3]);
  rr r=f(&s,nw); if(r.status){printf("status=%d\n",r.status);return 1;}
  double t[reps];for(int k=0;k<reps;k++){double a=now();for(int j=0;j<50;j++)r=f(&s,nw);t[k]=(now()-a)/50;}
  qsort(t,reps,sizeof(double),cmpd);
  printf("%-10s %6.3f ns/word  %.2f GB/s res=%lld\n",v[4],t[reps/2]/nw*1e9,nw*8/t[reps/2]/1e9,(long long)r.bits);
}
