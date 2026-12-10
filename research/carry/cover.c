#include <stdio.h>
static int S[]={0x2c,0x3a,0x5b,0x5d,0x7b,0x7d}; int N[64],nn;
int main(){ int base[]={9,10,13,32,0x22,0x2b,0x2d,0x2e,0x45,0x65,0x61,0x66,0x6c,0x6e,0x72,0x73,0x74,0x75};
 for(int i=0;i<18;i++)N[nn++]=base[i]; for(int d=0x30;d<0x3a;d++)N[nn++]=d;
 int best[4]={0}; 
 for(int fam=0;fam<6;fam++) for(int k=0;k<128;k++) for(int a=0;a<256;a++){
  #define F(b) (fam==0?(b&k)+a:fam==1?(b^k)+a:fam==2?(b|k)+a:fam==3?a-(b&k):fam==4?a-(b^k):a-(b|k))
  int ok=1; for(int b=0;b<128&&ok;b++){int v=F(b); if(v<0||v>255)ok=0;} if(!ok)continue;
  int cov[8]; for(int j=0;j<8;j++){ int clean=1; for(int i=0;i<nn;i++) if((F(N[i])>>j)&1) clean=0; cov[j]=0; if(clean) for(int i=0;i<6;i++) if((F(S[i])>>j)&1) cov[j]|=1<<i; }
  // best pair of bits
  for(int x=0;x<8;x++) for(int y=x;y<8;y++){ int u=cov[x]|cov[y]; int c=__builtin_popcount(u); if(c>best[0]||(c==best[0]&&0)){ best[0]=c; best[1]=fam; best[2]=k; best[3]=a; printf("cover %d fam%d k=%#x a=%#x bits %d,%d mask %02x\n",c,fam,k,a,x,y,u);} }
 }}
