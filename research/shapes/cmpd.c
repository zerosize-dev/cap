// cmpd A.so B.so file : first differing tape word
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
static fn_t ld(const char*p){void*h=dlopen(p,RTLD_NOW);fn_t f=dlsym(h,"cap_parse");return f;}
int main(int argc,char**argv){
  fn_t fa=ld(argv[1]),fb=ld(argv[2]); static uint64_t sa[2048],sb[2048];
  FILE*fp=fopen(argv[3],"rb");fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);
  size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); fread(s,1,n,fp);
  size_t tw=2*(size_t)n+2; uint64_t*ta=malloc(tw*8),*tb=malloc(tw*8);
  memset(ta,0x5a,tw*8);memset(tb,0x5a,tw*8);
  rs a={s,nw*8}; rsm xa={sa,sizeof sa},ya={ta,tw*8},xb={sb,sizeof sb},yb={tb,tw*8};
  rr ra=fa(&a,&xa,&ya,n), rb=fb(&a,&xb,&yb,n);
  printf("A %d/%lld B %d/%lld\n",ra.status,(long long)ra.bits,rb.status,(long long)rb.bits);
  size_t m=ra.bits<rb.bits?ra.bits:rb.bits; int c=0;
  for(size_t i=0;i<m&&c<6;i++) if(ta[i]!=tb[i] && !((i&1)==0 && ((ta[i]>>56)>=1&&(ta[i]>>56)<=4))){ c++; printf("word %zu (rec %zu): A=%016llx B=%016llx\n",i,i/2,(unsigned long long)ta[i],(unsigned long long)tb[i]);
     if((i&1)==0){ unsigned long long off=ta[i]&0xffffffffffffULL; printf("  A off %llu: %.40s\n",off,(char*)s+off);} }
  return 0;}
