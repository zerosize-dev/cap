#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*kf)(const rs*, rsm*, int64_t);
int main(int c,char**v){void*H=dlopen(v[1],RTLD_NOW);kf f=(kf)dlsym(H,"k_dhh");
 FILE*fp=fopen(v[2],"rb");fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);long W=n/8;uint64_t*s=calloc(W+16,8);if(fread(s,1,n,fp)!=n)return 1;
 double*o=calloc(W+16,8);rs a={s,(W+16)*8};rsm m={o,(W+16)*8};f(&a,&m,W);long bad=0,cnt=0;
 for(long i=0;i<W;i++){int b7=s[i]>>56;if(b7<0x20||b7>0x7e)continue;cnt++;double ref=(double)(1<<((s[i]>>52)&15));if(o[i]!=ref){if(bad<5)printf("w=%016lx got %g ref %g\n",s[i],o[i],ref);bad++;}}
 printf("dhh mismatches %ld / %ld\n",bad,cnt);}
