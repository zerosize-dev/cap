// find (x&k)+a / (x^k)+a / (x|k)+a / a-(x&k)... whose result bit j (j<7) flags exactly {,} among structurals/valid bytes and bit 7 flags the other 5
#include <stdio.h>
static int S5[]={0x3a,0x5b,0x5d,0x7b,0x7d}; int N[64],nn;
int main(){ int base[]={9,10,13,32,0x22,0x2b,0x2d,0x2e,0x45,0x65,0x61,0x66,0x6c,0x6e,0x72,0x73,0x74,0x75};
 for(int i=0;i<18;i++)N[nn++]=base[i]; for(int d=0x30;d<0x3a;d++)N[nn++]=d;
 int hits=0;
 for(int fam=0;fam<6;fam++) for(int k=0;k<128;k++) for(int a=0;a<256;a++){
  #define F(b) (fam==0?(b&k)+a:fam==1?(b^k)+a:fam==2?(b|k)+a:fam==3?a-(b&k):fam==4?a-(b^k):a-(b|k))
  int ok=1; for(int b=0;b<128&&ok;b++){int v=F(b); if(v<0||v>255)ok=0;} if(!ok)continue;
  // bit 7 flags (set) all of S5 and none of N
  int g=1; for(int i=0;i<5;i++) g&=(F(S5[i])>>7)&1; for(int i=0;i<nn;i++) if((F(N[i])>>7)&1) g=0; if(!g) { // try complement polarity
     g=1; for(int i=0;i<5;i++) g&=!((F(S5[i])>>7)&1); for(int i=0;i<nn;i++) if(!((F(N[i])>>7)&1)) g=0; if(!g) continue; }
  for(int j=0;j<7;j++){ int c1=(F(0x2c)>>j)&1; int c=1; for(int i=0;i<nn;i++) if(((F(N[i])>>j)&1)==c1) c=0; if(c){ if(hits++<20) printf("fam%d k=%#x a=%#x bit%d comma=%d\n",fam,k,a,j,c1);} }
 }
 printf("hits=%d\n",hits); }
