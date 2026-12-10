// End-to-end: baseline cap_parse vs flag-consuming cap_parse (flags from C reference or kernel) + kernel time.
// usage: ebench libcap.so libcapf.so libflag.so file [secs]
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { void *ptr; size_t byte_len; } rsm;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
typedef rr (*pf)(const rs*, rsm*, rsm*, int64_t);
typedef rr (*pff)(const rs*, rsm*, rsm*, const rs*, int64_t);
typedef rr (*kf)(const rs*, rsm*, int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int cmpd(const void*a,const void*b){double x=*(double*)a,y=*(double*)b;return x<y?-1:x>y;}
static int attn_byte(int b){return b==34||b==92||b<32||b>=128;}
static double secs=1.0; static volatile long sink;
#define MEDIAN(CALLEXPR, OUT) do{ CALLEXPR; double t0=now();long it=0;while(now()-t0<secs/10){CALLEXPR;it++;} \
  long per=it/4>0?it/4:1;double rates[4096];int k=0;t0=now(); \
  while((now()-t0<secs||k<5)&&k<4096){double s0=now();for(long i=0;i<per;i++){CALLEXPR;}rates[k++]=(now()-s0)/per;} \
  qsort(rates,k,sizeof(double),cmpd); OUT=rates[k/2];}while(0)
int main(int argc,char**argv){
  void*H0=dlopen(argv[1],RTLD_NOW),*H1=dlopen(argv[2],RTLD_NOW),*H2=dlopen(argv[3],RTLD_NOW);
  if(!H0||!H1||!H2){fprintf(stderr,"dlopen %s\n",dlerror());return 2;}
  pf base=(pf)dlsym(H0,"cap_parse"); pff capf=(pff)dlsym(H1,"cap_parse"); kf ka=(kf)dlsym(H2,"k_flagA3"), kc=(kf)dlsym(H2,"k_copy"), kfull=(kf)dlsym(H2,"k_flagFull");
  if(argc>5)secs=atof(argv[5]);
  FILE*fp=fopen(argv[4],"rb");fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);
  long nw=(n>>3)+2; uint64_t*src=calloc(nw+64,8); if(fread(src,1,n,fp)!=(size_t)n)return 2;fclose(fp);
  long W=(n+7)/8;
  static uint64_t st[2048]; size_t tw=2*(size_t)n+2; uint64_t*t1=malloc(tw*8),*t2=malloc(tw*8);
  double*fl=calloc(nw+64,8),*fk=calloc(nw+64,8);
  long quiet=0;
  for(long i=0;i<W;i++){int ref=0;for(int j=0;j<8;j++)if(attn_byte((src[i]>>(8*j))&255))ref=1; fl[i]=ref?0.0:1.0; quiet+=!ref;}
  rs a={src,nw*8}; rsm b={st,sizeof st}, d1={t1,tw*8}, d2={t2,tw*8}; rs f={fl,(nw+64)*8};
  rr r1=base(&a,&b,&d1,n); rr r2=capf(&a,&b,&d2,&f,n);
  int same = r1.status==r2.status && r1.bits==r2.bits && (r1.bits>>63 ? 1 : memcmp(t1,t2,(size_t)r1.bits*8)==0);
  double tb,tf,tk,tc,tkf;
  rsm fo={fk,(nw+64)*8};
  MEDIAN(base(&a,&b,&d1,n),tb);
  MEDIAN(capf(&a,&b,&d2,&f,n),tf);
  MEDIAN(ka(&a,&fo,W),tk);
  MEDIAN(kc(&a,&fo,W),tc);
  MEDIAN(kfull(&a,&fo,W),tkf);
  printf("%-34s base %.3f GB/s | consumer(ideal flags) %.3f GB/s | kernel7/8 %.2f | kernelFull %.2f GB/s (copy %.1f) | full+consumer %.3f GB/s | quiet words %.0f%% | tape %s\n",
    argv[4],n/tb/1e9,n/tf/1e9,n/tk/1e9,n/tkf/1e9,n/tc/1e9,n/(tf+tkf)/1e9,100.0*quiet/W,same?"IDENTICAL":"DIFFERENT");
  return 0;}
