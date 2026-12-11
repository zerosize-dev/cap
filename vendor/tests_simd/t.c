#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const void *ptr; size_t n; } rs;
typedef struct { void *ptr; size_t n; } rsm;
typedef struct { int32_t status; uint32_t r; uint64_t bits; } rr;
rr t_run(const rs*, rsm*, rsm*, int64_t);
static uint64_t rng=88172645463325252ull; static uint64_t nx(void){rng^=rng<<13;rng^=rng>>7;rng^=rng<<17;return rng;}
static uint64_t clmul(uint64_t a,uint64_t b){uint64_t r=0;for(int i=0;i<64;i++)if((b>>i)&1)r^=a<<i;return r;}
static uint64_t ref(int op,const uint8_t*p,uint64_t v){uint64_t m=0;uint8_t c=v&255;for(int i=0;i<64;i++){int h;uint8_t x=p[i];
 if(op==0)h=x==c; else if(op==1)h=x<c; else {h=0;for(int k=0;k<8;k++)h|=x==((v>>(8*k))&255);} if(h)m|=1ull<<i;}return m;}
int main(){
  const uint64_t KSET=2459547140094319148ull, KQ=34;
  uint64_t src[16], arg[4], out[16]; long bad=0, n=0;
  for(int it=0;it<200000;it++){
    uint8_t*b=(uint8_t*)src; const char al[]="\"\\{}[]:, \n\t\r0123abc\x00\x7f\x80\xff\x1f\x20";
    for(int i=0;i<128;i++) b[i]= (nx()&3)? al[nx()%(sizeof al-1)] : (uint8_t)nx();
    uint64_t off=nx()%65, val; int vm=nx()%4;
    val = vm==0? nx() : vm==1? (nx()&255) : vm==2? 0x2222222222222222ull*(nx()&1) + (nx()&0xff) : ((uint64_t)b[nx()%128] | ((uint64_t)b[nx()%128]<<8));
    arg[0]=off; arg[1]=val; arg[2]= (it&7)==0? 0 : (it&7)==1? ~0ull : nx()>>(nx()%64); arg[3]=nx();
    rs a={src,sizeof src}; rsm s={arg,sizeof arg}, o={out,sizeof out}; memset(out,0,sizeof out);
    rr r=t_run(&a,&s,&o,0); n++;
    const uint8_t*p=b+off; uint64_t A=arg[2];
    uint64_t e[15]={ref(0,p,val),ref(1,p,val),ref(2,p,val),(uint64_t)__builtin_popcountll(A),A?(uint64_t)__builtin_ctzll(A):64,A?(uint64_t)__builtin_clzll(A):64,clmul(A,arg[3]),ref(2,p,KSET),ref(0,p,KQ),ref(1,p,KQ),0,0,0,0,0};
    e[10]=(e[0]+e[2])^e[6];
    e[11]=((((ref(2,p,KSET)+e[0])^e[9])*3)+e[2])^e[8];
    e[12]=(uint64_t)(((unsigned __int128)A*arg[3])>>64);
    memcpy(&e[13], p+7, 8);
    { double q=(double)(int64_t)A/(double)(int64_t)arg[3]; memcpy(&e[14], &q, 8); }
    if(r.status){printf("status %d at it %d off %lu\n",r.status,it,off);bad++;continue;}
    for(int k=0;k<15;k++) if(out[k]!=e[k]){ if(bad<10) printf("it %d k=%d off=%lu val=%016lx got %016lx want %016lx\n",it,k,off,val,out[k],e[k]); bad++; }
  }
  printf("runs=%ld mismatches=%ld\n",n,bad);
  // OOB: off=65 (needs 129 bytes) and negative
  for(int t=0;t<3;t++){ int64_t offs[3]={65,-1,(int64_t)1<<62}; arg[0]=offs[t]; arg[1]=1; rs a={src,sizeof src}; rsm s={arg,sizeof arg}, o={out,sizeof out};
    rr r=t_run(&a,&s,&o,0); printf("oob off=%lld -> status=%d\n",(long long)offs[t],r.status); }
  return bad!=0;
}
