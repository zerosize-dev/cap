#include SRC
#include <stdio.h>
#include <time.h>
static double now(void){ struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec+t.tv_nsec*1e-9; }
int main(int c, char **v){ FILE*fp=fopen(v[1],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
  uint8_t*s=calloc(n+4096,1); if(fread(s,1,n,fp)){} int64_t *P=malloc(8*n); FILE*pf=fopen(v[2],"rb"); long nn=fread(P,8,n,pf);
  int W=atoi(v[3]); // working set: first W numbers, repeated
  int64_t *out=calloc(2*W+64,8); int64_t *R[NB]; double best=1e9; long reps=4000000/W;
  for(int rep=0;rep<7;rep++){ double t0=now();
    for(long it=0;it<reps;it++) for(int64_t k=0;k+NB<=W;k+=NB){ for(int j=0;j<NB;j++) R[j]=out+2*(k+j); numbatch(s,P+k,R,NB); }
    double dt=now()-t0; if(dt<best) best=dt; }
  printf("W=%d: %.2f ns/number\n", W, best*1e9/(reps*(double)(W/NB*NB))); }
