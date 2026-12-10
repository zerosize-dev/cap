#include <dlfcn.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
int main(){ void*h=dlopen("t/o/libalias.so",RTLD_NOW); rr(*f)(rsm*,rsm*,int64_t)=dlsym(h,"t_f");
 uint64_t buf[16]={0}; rsm a={buf,128}, b={buf,128}; rr r=f(&a,&b,1); printf("same: status=%d bits=%llx buf0=%llx\n",r.status,(long long)r.bits,(long long)buf[0]);
 uint64_t b2[16]={0}; rsm c={b2,128}; r=f(&a,&c,1); printf("diff: status=%d bits=%llx\n",r.status,(long long)r.bits);
 rsm a2={buf,64}, b3={buf+8,64}; r=f(&a2,&b3,1); printf("adjacent: status=%d\n",r.status);}
