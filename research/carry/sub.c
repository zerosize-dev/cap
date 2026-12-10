#include <stdio.h>
static int S[] = {0x2c,0x3a,0x5b,0x5d,0x7b,0x7d};
int N[64], nn;
int main(){ int base[]={9,10,13,32,0x22,0x2b,0x2d,0x2e,0x45,0x65,0x61,0x66,0x6c,0x6e,0x72,0x73,0x74,0x75};
 for(int i=0;i<18;i++)N[nn++]=base[i]; for(int d=0x30;d<0x3a;d++)N[nn++]=d;
 for(int sub=1;sub<64;sub++){ int found=0; char *how="";
  for(int fam=0;fam<3&&!found;fam++) for(int k=0;k<128&&!found;k++) for(int a=0;a<256&&!found;a++){
   int ok=1; for(int b=0;b<128&&ok;b++){int v=fam==0?(b&k)+a:fam==1?(b^k)+a:a-(b&k); if(v<0||v>255)ok=0;} if(!ok)continue;
   #define F(b) (fam==0?(b&k)+a:fam==1?(b^k)+a:a-(b&k))
   int fs=0,c=0; for(int i=0;i<6;i++) if(sub>>i&1){c++; fs+=(F(S[i])>>7)&1;}
   int ns=0; for(int i=0;i<nn;i++) ns+=(F(N[i])>>7)&1;
   if((fs==c&&ns==0)||(fs==0&&ns==nn)) {found=1; how=fam==0?"(x&k)+a":fam==1?"(x^k)+a":"a-(x&k)"; printf("subset %02x (%d structurals) 2-op: %s k=%#x a=%#x\n",sub,c,how,k,a);} }
 }
}
