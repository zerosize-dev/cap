#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
int main(int argc,char**argv){ void*h=dlopen("out/dbg/libdbg.so",RTLD_NOW); rr(*f)(const rs*,rsm*,int64_t,int64_t)=dlsym(h,"nr");
 const char*str=argv[1]; int arr=argc>2; size_t n=strlen(str); uint64_t*s=calloc(64,8); memcpy(s,str,n); uint64_t t[64]={0};
 rs a={s,64*8}; rsm d={t,64*8}; int neg=str[0]=='-'; int64_t pd=neg; int64_t targ=(int64_t)neg<<62|(int64_t)arr<<61;
 rr r=f(&a,&d,pd,targ); printf("status=%d res=%llx (n=%d pos=%d) t0=%016llx t1=%016llx\n",r.status,(long long)r.bits,(int)(r.bits>>32),(int)(r.bits&0xffffffff),(long long)t[0],(long long)t[1]);}
