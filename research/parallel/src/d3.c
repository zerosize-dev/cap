#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <time.h>
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f1)(int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int argc,char**argv){
  setvbuf(stdout,0,_IONBF,0);
  void*h=dlopen(argv[1],RTLD_NOW); if(!h){puts(dlerror());return 1;}
  const char*nm[]={"t_pingpong","t_pingspin"};
  for(int k=0;k<2;k++){ f1 f=dlsym(h,nm[k]);
    long ns[]={0,1000,10000,100000}; for(int ni=0;ni<4;ni++){ long n=ns[ni]; double best=1e9; rr r={0};
      for(int rep=0;rep<5;rep++){double t0=now(); r=f(n); double dt=now()-t0; if(dt<best)best=dt;}
      printf("%s n=%ld total=%.1f us status=%d sum=%llu\n",nm[k],n,best*1e6,r.status,(unsigned long long)r.bits);
      if(n==0) n=0; }
  }
}
