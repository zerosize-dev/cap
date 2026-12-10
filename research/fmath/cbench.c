// Generic driver: cbench lib.so sym file kinds nmode [secs]
//  kinds: string, one char per buffer param: r = input file bytes (aliased, same pointer each time),
//         m = zeroed scratch (16*len+4096 bytes, writable).
//  nmode: b = len bytes, k = ceil(len/64) blocks, w = ceil(len/8) words
// Prints GB/s (file bytes / time, median), result bits (as int64 and as double).
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { const void *ptr; size_t byte_len; } rs;
typedef struct { int32_t status; uint32_t reserved; uint64_t bits; } rr;
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int cmpd(const void*a,const void*b){double x=*(double*)a,y=*(double*)b;return x<y?-1:x>y;}
int main(int argc,char**argv){
  if(argc<6){fprintf(stderr,"usage\n");return 2;}
  void*h=dlopen(argv[1],RTLD_NOW);if(!h){fprintf(stderr,"%s\n",dlerror());return 2;}
  void*f=dlsym(h,argv[2]);if(!f){fprintf(stderr,"no sym\n");return 2;}
  const char*kinds=argv[4];char nmode=argv[5][0];double secs=argc>6?atof(argv[6]):1.0;
  FILE*fp=fopen(argv[3],"rb");if(!fp){perror("f");return 2;}
  fseek(fp,0,SEEK_END);long n=ftell(fp);rewind(fp);
  size_t pad=((n+4095)/4096)*4096+4096;uint8_t*src=calloc(pad,1);if(fread(src,1,n,fp)!=(size_t)n)return 2;fclose(fp);
  int nb=strlen(kinds);rs sl[6];
  for(int i=0;i<nb;i++){
    if(kinds[i]=='d'){size_t sz=16*(size_t)n+4096;uint64_t*p=calloc(sz,1);for(size_t j=0;j<sz/8;j++)p[j]=(j*2654435761u)&0xFFFFFFFFFFull;sl[i].ptr=p;sl[i].byte_len=sz;}
    else if(kinds[i]=='r'){sl[i].ptr=src;sl[i].byte_len=pad;}
    else{size_t sz=16*(size_t)n+4096;void*p=calloc(sz,1);sl[i].ptr=p;sl[i].byte_len=sz;}
  }
  int64_t len = nmode=='h'?((n+7)/8)*4: nmode=='b'?n: nmode=='k'?(n+63)/64: (n+7)/8;
  #define CALL() ({rr r_; switch(nb){ \
    case 1: r_=((rr(*)(rs*,int64_t))f)(&sl[0],len);break; \
    case 2: r_=((rr(*)(rs*,rs*,int64_t))f)(&sl[0],&sl[1],len);break; \
    case 3: r_=((rr(*)(rs*,rs*,rs*,int64_t))f)(&sl[0],&sl[1],&sl[2],len);break; \
    case 4: r_=((rr(*)(rs*,rs*,rs*,rs*,int64_t))f)(&sl[0],&sl[1],&sl[2],&sl[3],len);break; \
    default: r_=((rr(*)(rs*,rs*,rs*,rs*,rs*,int64_t))f)(&sl[0],&sl[1],&sl[2],&sl[3],&sl[4],len);} r_;})
  rr r=CALL();
  double t0=now();long it=0;while(now()-t0<secs/10){CALL();it++;}
  long per=it/4>0?it/4:1;double rates[4096];int k=0;t0=now();
  while((now()-t0<secs||k<5)&&k<4096){double s0=now();for(long i=0;i<per;i++)CALL();rates[k++]=(double)n*per/(now()-s0)/1e9;}
  qsort(rates,k,sizeof(double),cmpd);
  double d;memcpy(&d,&r.bits,8);
  printf("%s %s %.3f GB/s status=%d bits=%lld (f64 %g)\n",argv[2],argv[3],rates[k/2],r.status,(long long)r.bits,d);
  return 0;}
