// cmp libA libB file...  : compares result and tape word-for-word
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
static rr run(fn_t f,const uint8_t*data,long n,uint64_t**tape){
  size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); memcpy(s,data,n);
  static uint64_t st[2048]; size_t tw=2*(size_t)n+2; uint64_t*t=calloc(tw,8);
  rs a={s,nw*8}; rsm b={st,sizeof st},d={t,tw*8}; rr r=f(&a,&b,&d,n); free(s); *tape=t; return r; }
int main(int argc,char**argv){
  void*ha=dlopen(argv[1],RTLD_NOW),*hb=dlopen(argv[2],RTLD_NOW);
  fn_t fa=dlsym(ha,"cap_parse"),fb=dlsym(hb,"cap_parse"); int bad=0;
  for(int i=3;i<argc;i++){
    FILE*fp=fopen(argv[i],"rb"); fseek(fp,0,SEEK_END); long n=ftell(fp); rewind(fp);
    uint8_t*buf=malloc(n+1); if(fread(buf,1,n,fp)!=(size_t)n) return 2; fclose(fp);
    uint64_t*ta,*tb; rr ra=run(fa,buf,n,&ta), rb=run(fb,buf,n,&tb);
    int ok = ra.status==rb.status && ra.bits==rb.bits;
    if(ok && (int64_t)ra.bits>0) ok = memcmp(ta,tb,ra.bits*8)==0;
    if(!ok){ bad++; printf("MISMATCH %s: A=%lld B=%lld\n",argv[i],(long long)ra.bits,(long long)rb.bits);
      if((int64_t)ra.bits>0&&ra.bits==rb.bits) for(size_t k=0;k<ra.bits;k++) if(ta[k]!=tb[k]){printf(" word %zu: %016llx vs %016llx\n",k,(unsigned long long)ta[k],(unsigned long long)tb[k]); break;} }
    free(buf);free(ta);free(tb);
  }
  printf(bad?"FAIL %d\n":"all %d files identical\n", bad?bad:argc-3); return bad!=0; }
