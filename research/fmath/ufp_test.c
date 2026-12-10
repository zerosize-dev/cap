// brute-force candidate exact "unit in first place" formulas
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <stdlib.h>
static double bits2d(uint64_t b){double d;memcpy(&d,&b,8);return d;}
int main(){
  double phis[]={0x1p52+1, 0x1p53+2, 0x1p52+2, 0x1p51+1, 0x1p26+1};
  double ons[]={1-0x1p-53, 1-0x1p-52, 1+0x1p-52};
  for(int pi=0;pi<5;pi++)for(int oi=0;oi<3;oi++){
    long bad=0,tot=0;
    for(int e=1;e<2047-60;e++){
      for(int k=0;k<200;k++){
        uint64_t m;
        switch(k){case 0:m=0;break;case 1:m=1ull<<51;break;case 2:m=(1ull<<52)-1;break;case 3:m=(1ull<<51)+1;break;case 4:m=(1ull<<51)-1;break;
          default:m=(((uint64_t)rand()<<31)^rand()^((uint64_t)rand()<<50))&((1ull<<52)-1);}
        double p=bits2d(((uint64_t)e<<52)|m);
        double q=p*phis[pi]; // may overflow for large e; skip
        if(isinf(q))continue;
        volatile double r=q*ons[oi]; volatile double d=fabs(q-r);
        double U=bits2d((uint64_t)e<<52);
        tot++; if(d!=U)bad++;
      }
    }
    printf("phi#%d on#%d: bad %ld / %ld\n",pi,oi,bad,tot);
  }
}
