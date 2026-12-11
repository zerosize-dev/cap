// fdbg lib file spos [stop] : run frag_dbg(len, stop, spos) once (stack prefilled by func 27) and print result / header words
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t n; } rs;
typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*f1)(const rs*, rsm*, rsm*, int64_t, int64_t, int64_t);
int main(int argc,char**argv){
  void*h=dlopen(argv[1],RTLD_NOW); f1 fr=dlsym(h,"frag_dbg");
  FILE*fp=fopen(argv[2],"rb"); fseek(fp,0,SEEK_END); long n=ftell(fp); rewind(fp);
  size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+8,8); fread(s,1,n,fp); fclose(fp);
  long spos=atol(argv[3]); long stop=argc>4?atol(argv[4]):n+8;
  uint64_t*st=calloc(2048,8); size_t tw=2*(size_t)n+2+4096+4096; uint64_t*t=calloc(tw,8);
  rs a={s,nw*8}; rsm b={st,2048*8}, d={t,tw*8};
  rr r=fr(&a,&b,&d,n,stop,spos);
  printf("status=%d r=%u bits=%lld (0x%llx) st[2040]=%ld hdr: %ld %ld %ld\n",r.status,r.r,(long long)r.bits,(unsigned long long)r.bits,(long)st[2040],(long)st[1100],(long)st[1101],(long)st[1102]);
  return 0;}
