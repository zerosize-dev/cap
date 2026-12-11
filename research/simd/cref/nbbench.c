// isolated numbatch timing: include a probe, collect number positions from its own tape, time conversion only
#include SRC
#include <stdio.h>
#include <time.h>
static double now(void){ struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec+t.tv_nsec*1e-9; }
int main(int c, char **v){ FILE*fp=fopen(v[1],"rb"); fseek(fp,0,2); long n=ftell(fp); rewind(fp);
  size_t nw=(n>>3)+2; uint64_t*s=calloc(nw+64,8); if(fread(s,1,n,fp)){} static uint64_t st[2048]; size_t tw=2*n+2; int64_t*t=calloc(tw,8);
  rs a={s,nw*8}; rsm b={st,sizeof st}, d={t,tw*8}; rr r=fl(&a,&b,&d,n);
  int64_t *P=malloc(8*n), nn=0; FILE*pf=fopen(v[2],"rb"); nn=fread(P,8,n,pf); (void)r;
  int64_t *out=calloc(2*nn+64,8); int64_t *R[NB]; double best=1e9;
  for(int rep=0;rep<30;rep++){ double t0=now();
    for(int64_t k=0;k+NB<=nn;k+=NB){ for(int j=0;j<NB;j++) R[j]=out+2*(k+j); numbatch((const uint8_t*)s,P+k,R,NB); }
    double dt=now()-t0; if(dt<best) best=dt; }
  printf("%s: %ld numbers, %.2f ns/number\n", v[1], (long)nn, best*1e9/nn); }
