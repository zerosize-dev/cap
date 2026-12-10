// gcc -O2 -o search_cls search_cls.c ; exhaustive search for lane-safe 2/3-op tests flagging all 6 structurals {,:[]{} (hibit of lane result)
#include <stdio.h>
#include <string.h>
static int S[] = {0x2c,0x3a,0x5b,0x5d,0x7b,0x7d};
static int N[64]; static int nn;
static int hit(int (*f)(int,int,int,int), int p, int q, int r) { return 0; }
#define TRY(NAME, EXPR) do { int ok=1; for(int b=0;b<128&&ok;b++){int v=(EXPR); if(v<0||v>255) ok=0;} \
  if(ok){ int fs=0,ns=0; for(int i=0;i<6;i++){int b=S[i]; int v=(EXPR); fs+=(v>>7)&1;} \
   for(int i=0;i<nn;i++){int b=N[i]; int v=(EXPR); ns+=(v>>7)&1;} \
   if((fs==6&&ns==0)||(fs==0&&ns==nn)){ cnt[ci]++; if(shown[ci]++<4) printf("  %s k=%#x m=%#x a=%#x pol=%s\n",NAME,k,m,a,fs==6?"set":"clr"); } } } while(0)
int main(){
  int base[] = {9,10,13,32,0x22,0x2b,0x2d,0x2e,0x45,0x65,0x61,0x66,0x6c,0x6e,0x72,0x73,0x74,0x75};
  for(int i=0;i<18;i++) N[nn++]=base[i]; for(int d=0x30;d<0x3a;d++) N[nn++]=d;
  long cnt[8]={0}; int shown[8]={0};
  printf("2-op\n");
  for(int k=0;k<128;k++) for(int a=0;a<256;a++){ int m=k; int ci;
    ci=0; TRY("(x&m)+a", (b&m)+a); ci=1; TRY("(x^k)+a", (b^k)+a); ci=2; TRY("(x|k)+a", (b|k)+a);
    ci=3; TRY("a-(x&m)", a-(b&m)); ci=4; TRY("a-(x^k)", a-(b^k)); ci=5; TRY("a-(x|k)", a-(b|k)); }
  for(int i=0;i<6;i++) printf(" fam%d hits=%ld\n",i,cnt[i]);
  memset(cnt,0,sizeof cnt); memset(shown,0,sizeof shown);
  printf("3-op\n");
  for(int k=0;k<128;k++) for(int m=1;m<128;m++) for(int a=0;a<256;a++){ int ci;
    ci=0; TRY("((x^k)&m)+a", ((b^k)&m)+a); ci=1; TRY("a-((x^k)&m)", a-((b^k)&m));
    ci=2; TRY("((x&m)^k)+a", ((b&m)^k)+a); ci=3; TRY("((x|k)&m)+a", ((b|k)&m)+a); }
  for(int i=0;i<4;i++) printf(" fam%d hits=%ld\n",i,cnt[i]);
  return 0; }
