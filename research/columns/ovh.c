// per-call overhead of a c_export'd columnar kernel (k_copy from col.rls) for small n, and of a scalar export (sw_q with 1 block)
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
typedef struct{const void*p;size_t n;}rs; typedef struct{int32_t s;uint32_t r;uint64_t b;}rr;
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int c,char**v){void*h=dlopen(v[1],RTLD_NOW);rr(*f)(rs*,rs*,int64_t)=dlsym(h,v[2]);
 static double a[4096],b[4096];rs x={a,sizeof a},y={b,sizeof b};
 for(int n=0;n<=4096;n=n?n*8:8){long it=2000000;double t=now();for(long i=0;i<it;i++)f(&x,&y,n);double d=(now()-t)/it*1e9;printf("n=%d: %.1f ns/call\n",n,d);}
}
