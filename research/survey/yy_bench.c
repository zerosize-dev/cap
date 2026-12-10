// Times yyjson read (non-insitu, default flags) on a file. usage: yy_bench file.json [seconds]
#include "yyjson.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <string.h>
static int cmp(const void *a, const void *b){double x=*(double*)a,y=*(double*)b;return x<y?-1:x>y;}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int argc,char**argv){
  FILE*f=fopen(argv[1],"rb");fseek(f,0,SEEK_END);long n=ftell(f);fseek(f,0,SEEK_SET);
  char*buf=malloc(n+64);fread(buf,1,n,f);fclose(f);
  double secs=argc>2?atof(argv[2]):0.5;
  for(int insitu=0;insitu<2;insitu++){
    double *t=malloc(sizeof(double)*1000000);int c=0;double s=now();
    char*w=malloc(n+64);
    while(now()-s<secs&&c<1000000){
      double a;
      if(insitu){ for(long i=0;i<n;i+=64){} memcpy:; }
      a=now();
      yyjson_doc*d;
      if(insitu){ memcpy(w,buf,n); a=now(); d=yyjson_read_opts(w,n,YYJSON_READ_INSITU,NULL,NULL);} 
      else d=yyjson_read(buf,n,0);
      double b=now(); if(!d){printf("parse error\n");return 1;}
      yyjson_doc_free(d); t[c++]=b-a;}
    qsort(t,c,sizeof(double),cmp);
    printf("yyjson%s %7.3f GB/s (median of %d) best %7.3f\n",insitu?"-insitu":"",n/t[c/2]/1e9,c,n/t[0]/1e9);
  }
}
