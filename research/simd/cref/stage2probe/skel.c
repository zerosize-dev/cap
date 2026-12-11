#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <x86intrin.h>
__attribute__((noinline)) uint64_t sk1(const uint8_t*s,int64_t nb,const uint64_t*G){ uint64_t a=0;
  for(int64_t k=0;k<nb;k++){ uint64_t ev=G[k]; int64_t off=k<<6; while(ev){ int i=__builtin_ctzll(ev); ev&=ev-1; a+=s[off+i]; } } return a; }
__attribute__((noinline)) uint64_t sk2(const uint8_t*s,int64_t nb,const uint64_t*G){ uint64_t a=0; // branch on char like loop
  for(int64_t k=0;k<nb;k++){ uint64_t ev=G[k]; int64_t off=k<<6; while(ev){ int i=__builtin_ctzll(ev); ev&=ev-1; int c=s[off+i];
    if(c=='"'){a+=3;continue;} if((c|32)==125){a^=c;continue;} if((c|32)==123){a+=a>>3;continue;} a+=c; } } return a; }
__attribute__((noinline)) uint64_t sk3(const uint8_t*s,int64_t nb,const uint64_t*G){ uint64_t a=0; // popcount, no branches
  for(int64_t k=0;k<nb;k++){ a+=__builtin_popcountll(G[k])+s[k<<6]; } return a; }
int main(int argc,char**argv){
  FILE*f=fopen(argv[1],"rb"); fseek(f,0,2); long L=ftell(f); fseek(f,0,0); uint8_t*s=calloc(L+128,1); if(fread(s,1,L,f)){} fclose(f);
  f=fopen(argv[2],"rb"); long nb; if(fread(&nb,8,1,f)){} uint64_t*G=malloc(3*nb*8); if(fread(G,8,3*nb,f)){} fclose(f);
  uint64_t m[3]={-1,-1,-1},x=0; for(int r=0;r<40;r++){ uint64_t a=__rdtsc(); x+=sk1(s,nb,G); uint64_t b=__rdtsc(); x+=sk2(s,nb,G); uint64_t c=__rdtsc(); x+=sk3(s,nb,G); uint64_t d=__rdtsc();
    if(b-a<m[0])m[0]=b-a; if(c-b<m[1])m[1]=c-b; if(d-c<m[2])m[2]=d-c; }
  printf("skel=%lu dispatch=%lu popcnt=%lu (%lu)\n",m[0],m[1],m[2],x&1);
}
