#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
static uint64_t s=88172645463325252ull; static uint64_t rnd(){s^=s<<13;s^=s>>7;s^=s<<17;return s;}
int main(int c,char**v){long n=atol(v[1]);const int sp[]={0x1f,0x20,0x21,0x22,0x23,0x5b,0x5c,0x5d,0x7e,0x7f,0x80,0x00,0x01,0xff,0x0a,0x7d,0x7b};
 for(long i=0;i<n;i++){uint64_t w=0;int mode=rnd()%4;
  for(int j=0;j<8;j++){uint64_t b;int r=rnd()%100;
   if(mode==0) b=0x20+rnd()%0x60; else if(mode==1){b=(r<6)?sp[rnd()%17]:0x20+rnd()%0x60;} else if(mode==2){b=(r<30)?sp[rnd()%17]:(r<50?rnd()&255:0x20+rnd()%0x60);} else b=rnd()&255;
   w|=b<<(8*j);} fwrite(&w,8,1,stdout);} }
