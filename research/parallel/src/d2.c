#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f3)(int64_t,int64_t,int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int argc,char**argv){
  setvbuf(stdout,0,_IONBF,0);
  void*h=dlopen(argv[1],RTLD_NOW); if(!h){puts(dlerror());return 1;}
  long nbytes = argc>2? atol(argv[2]) : 3*1024*1024; int P = argc>3? atoi(argv[3]) : 21;
  uint64_t*buf=aligned_alloc(4096,nbytes); uint64_t x=88172645463325252ull; uint64_t ref=0;
  for(long i=0;i<nbytes/8;i++){x^=x<<13;x^=x>>7;x^=x<<17;buf[i]=x;ref^=x;}
  for(int n=1;n<=4;n++){
    char nm[16]; sprintf(nm,"t_scan%d",n); f3 f=dlsym(h,nm);
    double t[2];
    for(int pi=0;pi<2;pi++){
      int p = pi?P:1; double best=1e9; rr r={0};
      for(int rep=0;rep<15;rep++){double t0=now(); r=f((int64_t)buf,nbytes,p); double dt=now()-t0; if(dt<best)best=dt;}
      t[pi]=best;
      if(r.bits!=ref || r.status) printf("  MISMATCH n=%d p=%d st=%d got=%llx ref=%llx\n",n,p,r.status,(unsigned long long)r.bits,(unsigned long long)ref);
    }
    double scan_bytes = (double)nbytes*(P-1);
    printf("workers=%d  copy-in+spawn(1 pass)=%.1f us  total(%d passes)=%.1f us  scan-only agg bandwidth=%.2f GB/s\n",n,t[0]*1e6,P,t[1]*1e6,scan_bytes/(t[1]-t[0])/1e9);
  }
}
