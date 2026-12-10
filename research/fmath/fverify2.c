// two-pass full-word flag verification: A3 then B(src+7, FA+8).   usage: fverify2 lib file
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*kfa)(const rs*, rsm*, int64_t);
typedef rr (*kfb)(const rs*, rsm*, int64_t);
static int attn_byte(int b){return b==34||b==92||b<32||b>=128;}
int main(int argc,char**argv){
  void*H=dlopen(argv[1],RTLD_NOW);kfa fa=(kfa)dlsym(H,"k_flagA3");kfb fb=(kfb)dlsym(H,"k_flagB");
  FILE*fp=fopen(argv[2],"rb");fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);
  long W=(n+7)/8; uint8_t*buf=calloc(W*8+64,1); if(fread(buf,1,n,fp)!=(size_t)n)return 2; fclose(fp);
  uint64_t*src=(uint64_t*)buf; double*out=calloc(W+16,8);
  rs a={buf,W*8+64}; rsm o={out,(W+16)*8};
  rr r=fa(&a,&o,W); if(r.status){printf("A status %d\n",r.status);return 1;}
  if(argc>3){ kfa ff=(kfa)dlsym(H,"k_flagFull"); memset(out,0,(W+16)*8); r=ff(&a,&o,W); if(r.status){printf("F status %d\n",r.status);return 1;}
    long fn=0,fpp=0,att=0;for(long i=0;i<W;i++){int ref=0;for(int j=0;j<8;j++)if(attn_byte((src[i]>>(8*j))&255))ref=1;int got=(out[i]==0.0);att+=ref;if(ref&&!got){fn++;if(fn<4)printf("FN %016lx\n",src[i]);}if(!ref&&got)fpp++;}
    printf("flagFull %s: words %ld attention %ld (%.1f%%) false-neg %ld false-pos %ld %s\n",argv[2],W,att,100.0*att/W,fn,fpp,fn?"FAIL":"OK"); return fn!=0;}
  rs a7={buf+7,W*8+64-7}; rsm o8={out+1,(W+15)*8};
  r=fb(&a7,&o8,W-1); if(r.status){printf("B status %d\n",r.status);return 1;}
  long fn=0,fpp=0,att=0;
  for(long i=1;i<W;i++){int ref=0;for(int j=0;j<8;j++)if(attn_byte((src[i]>>(8*j))&255))ref=1;int got=(out[i]==0.0);att+=ref;if(ref&&!got)fn++;if(!ref&&got)fpp++;}
  printf("%s: words %ld attention %ld (%.1f%%) false-neg %ld false-pos %ld %s\n",argv[2],W,att,100.0*att/W,fn,fpp,fn?"FAIL":"OK");
  return fn!=0;}
