#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*kf)(const rs*, rsm*, int64_t);
static int attn_byte(int b){return b==34||b==92||b<32||b>=128;}
int main(int c,char**v){void*H=dlopen(v[1],RTLD_NOW);kf f=(kf)dlsym(H,v[2]);
 FILE*fp=fopen(v[3],"rb");fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);long W=n/8;uint64_t*s=calloc(W+16,8);fread(s,1,n,fp);
 double*o=calloc(W+16,8);rs a={s,(W+16)*8};rsm m={o,(W+16)*8};f(&a,&m,W);
 for(long i=0;i<W;i++){int ref=0;for(int j=0;j<8;j++)if(j!=6&&attn_byte((s[i]>>(8*j))&255))ref=1; if(ref&&o[i]!=0.0)printf("FN %016lx\n",s[i]);}
}
