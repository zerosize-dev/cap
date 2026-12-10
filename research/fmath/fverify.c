// Verify fmath kernels against a C reference on a file.  usage: fverify lib.so file
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*kf)(const rs*, rsm*, int64_t);
static void *H;
static kf get(const char*n){kf f=(kf)dlsym(H,n);if(!f){fprintf(stderr,"no %s\n",n);exit(2);}return f;}
static int attn_byte(int b){return b==34||b==92||b<32||b>=128;}
int main(int argc,char**argv){
  H=dlopen(argv[1],RTLD_NOW);if(!H){fprintf(stderr,"%s\n",dlerror());return 2;}
  FILE*fp=fopen(argv[2],"rb");fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);
  long nw=(n>>3)+2; uint64_t*src=calloc(nw+16,8); if(fread(src,1,n,fp)!=(size_t)n)return 2;fclose(fp);
  long W=(n+7)/8; // full words incl. partial tail word (zero padded)
  double*out=calloc(W+16,8); rs a={src,(nw+16)*8}; rsm o={out,(W+16)*8};
  long bad=0,tot=0;
  // debug kernels over "domain" words: byte7 in [0x20,0x7e]  (normal, positive, finite after scaling)
  const char*names[]={"dm","db0","db1","db2","db3","db4","db5","dn6"};
  for(int ki=0;ki<8;ki++){
    char sym[16]; snprintf(sym,16,"k_%s",names[ki]); kf f=get(sym);
    memset(out,0,(W+16)*8); rr r=f(&a,&o,W); if(r.status){printf("status %d\n",r.status);return 1;}
    long mis=0,cnt=0;
    for(long i=0;i<W;i++){uint64_t w=src[i];int b7=w>>56; if(b7<0x20||b7>0x7e)continue; cnt++;
      double ref; uint64_t m=w&0xFFFFFFFFFFFFFull;
      if(ki==0) ref=(double)m; else if(ki==7) ref=(double)((w>>48)&15); else {int j=ki-1;ref=(double)((w>>(8*j))&255);}
      if(out[i]!=ref){ if(mis<3)printf("  %s mismatch word %ld w=%016llx got %.17g ref %.17g\n",names[ki],i,(unsigned long long)w,out[i],ref); mis++;}
    }
    printf("%-4s domain words %ld mismatches %ld\n",names[ki],cnt,mis);bad+=mis;
  }
  for(int j=0;j<6;j++){ char sym[16]; snprintf(sym,16,"k_dd%d",j); kf f=get(sym);
    memset(out,0,(W+16)*8); rr r=f(&a,&o,W); if(r.status){printf("status %d\n",r.status);return 1;}
    long mis=0,cnt=0;
    for(long i=0;i<W;i++){uint64_t w=src[i];int b7=w>>56; if(b7<0x20||b7>0x7e)continue; cnt++;
      int64_t mp=(int64_t)(w&0xFFFFFFFFFFFFFull)-0x202020202020LL; double ref=(double)((mp>>(8*j))&255);
      if(out[i]!=ref){ if(mis<3)printf("  dd%d mismatch word %ld w=%016llx got %.17g ref %.17g\n",j,i,(unsigned long long)w,out[i],ref); mis++;}}
    printf("dd%d  domain words %ld mismatches %ld\n",j,cnt,mis);bad+=mis;}
  // flags: bytes 0..5 and 7
  const char*fn[]={"flagA","flagA2","flagA3"};
  for(int fi=0;fi<3;fi++){
    char sym[16];snprintf(sym,16,"k_%s",fn[fi]);kf f=get(sym);
    memset(out,0,(W+16)*8); rr r=f(&a,&o,W); if(r.status){printf("status %d\n",r.status);return 1;}
    long fn_=0,fp_=0,att=0;
    for(long i=0;i<W;i++){uint64_t w=src[i];int ref=0;for(int j=0;j<8;j++)if(j!=6&&attn_byte((w>>(8*j))&255))ref=1;
      int got=(out[i]==0.0); // 0.0 == attention
      if(out[i]!=0.0&&out[i]!=1.0){printf("bad value %g\n",out[i]);return 1;}
      att+=ref; if(ref&&!got)fn_++; if(!ref&&got)fp_++; }
    printf("%s words %ld attention(ref) %ld false-neg %ld false-pos %ld\n",fn[fi],W,att,fn_,fp_);
    bad+=fn_;
  }
  printf("%s: %s\n",argv[2],bad?"FAIL":"OK");
  return bad!=0;
}
