// cmp A.so B.so files... : compare cap_parse result + tape words between two libs.
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*fn_t)(const rs *, rsm *, rsm *, int64_t);
static fn_t ld(const char*p){void*h=dlopen(p,RTLD_NOW);if(!h){fprintf(stderr,"%s\n",dlerror());exit(2);}fn_t f=dlsym(h,"cap_parse");if(!f)exit(2);return f;}
int main(int argc,char**argv){
  fn_t fa=ld(argv[1]),fb=ld(argv[2]); int bad=0,n_ok=0,n_err=0;
  static uint64_t sa[2048],sb[2048];
  for(int i=3;i<argc;i++){
    FILE*fp=fopen(argv[i],"rb"); if(!fp){perror(argv[i]);continue;}
    fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);
    size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); if(n&&fread(s,1,n,fp)!=(size_t)n)return 2; fclose(fp);
    size_t tw=2*(size_t)n+2; uint64_t*ta=malloc(tw*8),*tb=malloc(tw*8);
    memset(ta,0x5a,tw*8);memset(tb,0x5a,tw*8);if(getenv("GARB")){for(int q=0;q<2048;q++){sa[q]=sb[q]=0x2222222222222222ULL*(q&1)+0x0123456789abcdefULL*q+q;}}else{memset(sa,0,sizeof sa);memset(sb,0,sizeof sb);}
    rs a={s,nw*8}; rsm xa={sa,sizeof sa},ya={ta,tw*8},xb={sb,sizeof sb},yb={tb,tw*8};
    rr ra=fa(&a,&xa,&ya,n), rb=fb(&a,&xb,&yb,n);
    int ok=ra.status==rb.status&&ra.bits==rb.bits;
    if(ok&&(int64_t)ra.bits>0&&ra.status==0) { if(memcmp(ta,tb,ra.bits*8)){ok=0;} n_ok++; } else n_err++;
    if(!ok){bad++; if(bad<20)printf("MISMATCH %s: A=%d/%lld B=%d/%lld\n",argv[i],ra.status,(long long)ra.bits,rb.status,(long long)rb.bits);}
    free(s);free(ta);free(tb);
  }
  printf("files=%d ok_parse=%d err_cases=%d mismatches=%d\n",argc-3,n_ok,n_err,bad);
  return bad!=0;
}
