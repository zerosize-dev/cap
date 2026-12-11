#include <stdio.h>
#include <stdlib.h>
#include <immintrin.h>
#include <stdint.h>
#include <string.h>
static uint8_t BF[3][8][64] __attribute__((aligned(64)));  // butterfly indices
static int bf_init=0;
static void bfinit(void){
  // element id = k*64 + q*8 + j  (block k, qword q, plane j); initial: vector k, byte q*8+j (after the tile transpose)
  int el[8][64], nx[8][64];
  for(int k=0;k<8;k++) for(int b=0;b<64;b++) el[k][b]=k*64+b;
  for(int s=0;s<3;s++){
    for(int o=0;o<8;o++){
      int pa=o, pb=o^(1<<s), lo= (o>>s)&1 ? pb : pa, hi= (o>>s)&1 ? pa : pb; // vpermt2b(a=vec lo, b=vec hi)
      (void)hi; int A_=o<pb?o:pb, B_=o<pb?pb:o;
      // candidate elements: those in A_ or B_ whose j bit s == (o>>s)&1
      int cand[64], nc=0;
      for(int src=0;src<2;src++){ int v= src?B_:A_; for(int b=0;b<64;b++){ int e=el[v][b], j=e&7; if(((j>>s)&1)==((o>>s)&1)) cand[nc++]=e; } }
      // order: final stage -> byte = k*8+q ; otherwise any fixed order (sort by id)
      for(int x=0;x<nc;x++) for(int y=x+1;y<nc;y++){
        int ex=cand[x], ey=cand[y], kx=ex>>6, qx=(ex>>3)&7, ky=ey>>6, qy=(ey>>3)&7;
        int key_x = s==2 ? kx*8+qx : ex, key_y = s==2 ? ky*8+qy : ey;
        if(key_y<key_x){ cand[x]=ey; cand[y]=ex; } }
      for(int b=0;b<64;b++){ int e=cand[b], f=-1;
        for(int bb=0;bb<64;bb++) if(el[A_][bb]==e){ f=bb; break; }
        if(f<0) for(int bb=0;bb<64;bb++) if(el[B_][bb]==e){ f=64+bb; break; }
        BF[s][o][b]=(uint8_t)f; nx[o][b]=e; }
      (void)lo;
    }
    for(int o=0;o<8;o++) for(int b=0;b<64;b++) el[o][b]=nx[o][b];
  }
  bf_init=1; }
static inline void bfly(__m512i v[8]){
  __m512i u[8];
  for(int s=0;s<3;s++){
    for(int o=0;o<8;o++){ int pb=o^(1<<s); int A_=o<pb?o:pb, B_=o<pb?pb:o;
      u[o]=_mm512_permutex2var_epi8(v[A_],_mm512_load_si512(BF[s][o]),v[B_]); }
    for(int o=0;o<8;o++) v[o]=u[o]; } }
// tile transpose: byte (8q+i) of the result = plane i of bytes 8q..8q+7, bit b = bit i of byte 8q+b
static inline __m512i tile(__m512i cls){
  const __m512i E=_mm512_set1_epi64(0x8040201008040201ULL);
  __m512i t=_mm512_gf2p8affine_epi64_epi8(E,cls,0);           // bit j <- byte 7-j : reversed
  const __m512i R=_mm512_set1_epi64(0x8040201008040201ULL);    // per-byte bit reversal
  return _mm512_gf2p8affine_epi64_epi8(t,R,0); }

int main(){
  bfinit(); srand(1); uint8_t buf[8][64] __attribute__((aligned(64)));
  for(int k=0;k<8;k++) for(int i=0;i<64;i++) buf[k][i]=rand();
  __m512i P[8]; for(int k=0;k<8;k++) P[k]=tile(_mm512_load_si512(buf[k]));
  // check tile: byte 8q+j = plane j of bytes 8q..8q+7
  uint8_t T0[64]; _mm512_storeu_si512(T0,P[0]); int bad=0;
  for(int q=0;q<8;q++) for(int j=0;j<8;j++){ int want=0; for(int b=0;b<8;b++) want|=((buf[0][8*q+b]>>j)&1)<<b; if(T0[8*q+j]!=want) bad++; }
  printf("tile bad %d\n",bad);
  bfly(P); bad=0;
  for(int j=0;j<8;j++){ uint64_t L[8]; _mm512_storeu_si512(L,P[j]);
    for(int k=0;k<8;k++){ uint64_t want=_mm512_test_epi8_mask(_mm512_load_si512(buf[k]),_mm512_set1_epi8(1<<j)); if(L[k]!=want){ bad++; if(bad<4) printf("j%d k%d got %016lx want %016lx\n",j,k,L[k],want);} } }
  printf("bfly bad %d\n",bad);
}
