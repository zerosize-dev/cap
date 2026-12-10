// cmpmany A.so B.so linesfile... : every line of each file is one document (without the newline); compares result and tape.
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
  fn_t fa=ld(argv[1]),fb=ld(argv[2]); long bad=0,n_ok=0,n_err=0,tot=0;
  static uint64_t sa[2048],sb[2048]; static char line[1<<16];
  for(int i=3;i<argc;i++){
    FILE*fp=fopen(argv[i],"rb"); if(!fp){perror(argv[i]);continue;}
    while(fgets(line,sizeof line,fp)){
      long n=strlen(line); if(n&&line[n-1]=='\n') line[--n]=0; if(!n) continue;
      size_t nw=(n>>3)+2; uint64_t s[nw+8]; memset(s,0,sizeof s); memcpy(s,line,n);
      size_t tw=2*(size_t)n+2; uint64_t ta[tw],tb[tw];
      memset(ta,0x5a,sizeof ta);memset(tb,0x5a,sizeof tb);memset(sa,0,sizeof sa);memset(sb,0,sizeof sb);
      rs a={s,nw*8}; rsm xa={sa,sizeof sa},ya={ta,tw*8},xb={sb,sizeof sb},yb={tb,tw*8};
      rr ra=fa(&a,&xa,&ya,n), rb=fb(&a,&xb,&yb,n);
      int ok=ra.status==rb.status&&ra.bits==rb.bits;
      if(ok&&(int64_t)ra.bits>0&&ra.status==0){ if(memcmp(ta,tb,ra.bits*8)) ok=0; n_ok++; } else n_err++;
      tot++;
      if(!ok){bad++; if(bad<20)printf("MISMATCH [%s] A=%d/%lld B=%d/%lld\n",line,ra.status,(long long)ra.bits,rb.status,(long long)rb.bits);}
    }
    fclose(fp);
  }
  printf("docs=%ld ok_parse=%ld err_cases=%ld mismatches=%ld\n",tot,n_ok,n_err,bad);
  return bad!=0;
}
