#include <dlfcn.h>
#include <stdio.h>
#include <stdint.h>
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
int main(){ void*h=dlopen("t/o/libf64t.so",RTLD_NOW); rr(*f)(rsm*,int64_t)=dlsym(h,"t_f");
 uint64_t buf[16]={0}; rsm a={buf,128}; rr r=f(&a,1); printf("status=%d buf0=%llx\n",r.status,(long long)buf[0]);}
