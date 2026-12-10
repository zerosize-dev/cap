// reference checksum: xor of all masks for variants
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
int main(int c,char**v){FILE*f=fopen(v[1],"rb");fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);long nb=(n+63)/64;uint8_t*b=calloc(nb*64+64,1);fread(b,1,n,f);
 uint64_t q=0,qs=0,qbsw=0,so=0;
 for(long i=0;i<nb;i++){uint64_t Q=0,B=0,S=0,W=0;for(int j=0;j<64;j++){uint8_t x=b[i*64+j];
  if(x=='"')Q|=1ull<<j;if(x=='\\')B|=1ull<<j;if(strchr("{}[]:,",x)&&x)S|=1ull<<j;if(x==' '||x=='\n'||x=='\t'||x=='\r')W|=1ull<<j;}
  q^=Q;qs^=Q^S;so^=S;qbsw^=Q^B^S^W;}
 printf("S=%lld ",(long long)so);printf("q=%lld qs=%lld qbsw=%lld\n",(long long)q,(long long)qs,(long long)qbsw);}
