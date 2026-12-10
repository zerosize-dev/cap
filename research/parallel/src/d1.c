#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f1)(int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int argc,char**argv){ setvbuf(stdout,0,_IONBF,0);
  void*h=dlopen(argv[1],RTLD_NOW); if(!h){puts(dlerror());return 1;}
  const char*names[]={"t_nop","t_spawn1","t_spawn3"}; long iters[]={20000000,20000,20000};
  for(int k=0;k<3;k++){
    f1 f=dlsym(h,names[k]); rr r=f(2);
    printf("%s(2): status=%d bits=%llu\n",names[k],r.status,(unsigned long long)r.bits);
    if(k==0){ double t0=now(); for(long i=0;i<iters[k];i++) f(i); double dt=now()-t0; printf("  per C call: %.1f ns\n",dt/iters[k]*1e9);}
    else { double best=1e9; for(int rep=0;rep<5;rep++){double t0=now(); r=f(iters[k]); double dt=now()-t0; if(dt<best)best=dt;} printf("  per iteration (spawn+join): %.2f us  status=%d bits=%llu\n",best/iters[k]*1e6,r.status,(unsigned long long)r.bits);}
  }
}
