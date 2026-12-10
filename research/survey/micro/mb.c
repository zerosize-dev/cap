// micro driver: mb lib.so n reps  -> ns per iteration (median) and result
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
  long n=atol(v[2]);int reps=atoi(v[3]);
  uint8_t*buf=aligned_alloc(64,1048576);for(int i=0;i<1048576;i++)buf[i]=(i*2654435761u)>>13;
  rs s={buf,1048576};
  rr r=f(&s,n); if(r.status){printf("status=%d\n",r.status);return 1;}
  double t[reps];for(int k=0;k<reps;k++){double a=now();for(int j=0;j<20;j++)r=f(&s,n);t[k]=(now()-a)/20;}
  qsort(t,reps,sizeof(double),cmpd);
  printf("%-14s %6.3f ns/iter  (%.0f us/call) result=%lld\n",v[4],t[reps/2]/n*1e9,t[reps/2]*1e6,(long long)r.bits);
}
