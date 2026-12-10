#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
typedef struct { const void *ptr; size_t n; } rs; typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
int main(){ void*h=dlopen("out/libt5.so",RTLD_NOW); rr(*f)(rsm*,int64_t)=dlsym(h,"t_send"); static int64_t b[1024]; rsm d={b,sizeof b}; rr r=f(&d,0); printf("status=%d bits=%llu\n",r.status,(unsigned long long)r.bits);}
