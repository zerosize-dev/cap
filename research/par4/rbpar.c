// rbpar lib.so symbol file [secs] [knob] : throughput for cap_parse_par ABI (symbol cap_parse -> plain ABI)
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef struct { const void *ptr; size_t n; } rs;
typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
typedef rr (*fp)(const rs*, rsm*, rsm*, int64_t, int64_t, int64_t);
typedef rr (*f0)(const rs*, rsm*, rsm*, int64_t);
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int cmpd(const void*a,const void*b){double x=*(double*)a,y=*(double*)b;return x<y?-1:x>y;}
int main(int argc,char**argv){
  void*h=dlopen(argv[1],RTLD_NOW); if(!h){fprintf(stderr,"%s\n",dlerror());return 2;}
  int par = strstr(argv[2],"par")!=0; void*sym=dlsym(h,argv[2]);
  double secs=argc>4?atof(argv[4]):1.0; long long knob=argc>5?atoll(argv[5]):0;
  FILE*ff=fopen(argv[3],"rb"); fseek(ff,0,SEEK_END); long n=ftell(ff); rewind(ff);
  size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); if(fread(s,1,n,ff)!=(size_t)n)return 2; fclose(ff);
  uint64_t*st=calloc(2048,8); size_t tw=2*(size_t)n+2+4096; uint64_t*t=malloc(tw*8); memset(t,1,tw*8);
  rs a={s,nw*8}; rsm b={st,2048*8}, d={t,tw*8};
  #define CALL() (par? ((fp)sym)(&a,&b,&d,n|(knob<<32),(int64_t)s,(int64_t)t) : ((f0)sym)(&a,&b,&d,n))
  rr r=CALL(); long mode0=st[2040];
  double t0=now(); long it=0; while(now()-t0<secs/10){CALL();it++;}
  long per=it/4>0?it/4:1; double rates[4096],us[4096]; int k=0; t0=now(); long fbs=0,runs=0;
  while((now()-t0<secs||k<5)&&k<4096){double s0=now(); for(long i=0;i<per;i++){CALL(); runs++; if(par&&st[2040]!=1)fbs++;}
    double dt=now()-s0; rates[k]=(double)n*per/dt/1e9; us[k]=dt/per*1e6; k++;}
  qsort(rates,k,sizeof(double),cmpd); qsort(us,k,sizeof(double),cmpd);
  printf("%s %.3f GB/s %.1f us result=%lld status=%d mode=%ld fb=%ld/%ld reason=%ld\n",argv[3],rates[k/2],us[k/2],(long long)r.bits,r.status,mode0,fbs,runs,(long)st[2041]);
  if(getenv("T")){ int N=atoi(getenv("T")); static double v[64][2000]; const char*nm[64]; int nv=0;
    for(int rep=0;rep<N;rep++){ CALL(); long m0=st[1899]; int q=0;
      #define REC(name,val) do{ v[q][rep]=((long)(val)-m0)/1000.0; nm[q]=name; q++; }while(0)
      REC("main.spawnd",st[1897]); REC("main.bounds",st[1898]); REC("main.go",st[1900]); REC("main.frag0done",st[1901]); REC("main.waited",st[1902]); REC("main.stitched",st[1903]); REC("main.done2",st[1904]); REC("main.joinstart",st[1905]); REC("main.joined",st[1906]); REC("main.dropped",st[1907]); REC("main.end",st[1908]); for(int w=1;w<=3;w++){ char*nn=malloc(32); sprintf(nn,"w%d.fin",w); REC(nn,st[1980+w]); nn=malloc(32); sprintf(nn,"m.finrecv%d",w); REC(nn,st[1984+w]); nn=malloc(32); sprintf(nn,"m.joinw%d",w); REC(nn,st[1988+w]); }
      for(int w=1;w<=3;w++){ long*p=(long*)&st[1910+8*w]; const char*n[7]={"start","copied","parsed","exported","gotbase","copiedout","exit"};
        for(int k=0;k<7;k++){ char*nn=malloc(32); sprintf(nn,"w%d.%s",w,n[k]); REC(nn,p[k]); } const char*n2[5]={"regnew","gated","popsrc","poptape","patched"}; for(int k=0;k<5;k++){ char*nn=malloc(32); sprintf(nn,"w%d.%s",w,n2[k]); REC(nn,st[1950+6*w+1+k]); } nv=q; }
      nv=q; }
    if(getenv("TR")){ printf("TRH"); for(int k=0;k<nv;k++)printf(" %s",nm[k]); printf("\n"); for(int rep=0;rep<N;rep++){ printf("TR"); for(int k=0;k<nv;k++)printf(" %.0f",v[k][rep]); printf("\n"); } }
    for(int k=0;k<nv;k++){ qsort(v[k],N,sizeof(double),cmpd); printf("%-18s %7.0f  (p10 %5.0f p90 %5.0f)\n",nm[k],v[k][N/2],v[k][N/10],v[k][N*9/10]); } }
  return 0;}
