e=open('ev3.h').read()
head=e[:e.index("static inline int64_t ev3(")]
body=e[e.index("static inline int64_t ev3("):]
loop2a=body[body.index("  for(int64_t b=0;b<nblk;b++){"):body.index("  int64_t nw=(ne>>6)+1;")]
loop2b=body[body.index("  for(int64_t j=0;j<ne;j+=8){"):body.index("  *nqp=nq;")]
part2c=body[body.index("  // 2c: containers"):body.rindex("  return 2*ne;")]
pre=body[body.index("  int64_t nw=(ne>>6)+1;"):body.index("  // 2b")]
L2b=loop2b.replace("for(int64_t j=0;j<ne;j+=8){ __mmask8 live= ne-j>=8 ? 0xFF : (__mmask8)((1u<<(ne-j))-1);",
 "for(;j<ne;j+=8){ if(!fin && ne-j<8) break; __mmask8 live= ne-j>=8 ? 0xFF : (__mmask8)((1u<<(ne-j))-1);")
L2b=L2b.replace("int ns=__builtin_popcount(isq);","int ns=__builtin_popcount(isq); if(!fin && sidx+ns>ncq) break;")
L2b=L2b.replace("if(e){ *err=e; return -1; }","if(e){ rc=e; goto out; }")
L2b=L2b.replace("if(!okl){ *err=-10; return -1; }","if(!okl){ rc=-10; goto out; }")
assert "fin" in L2b and "rc=-10" in L2b and "rc=e" in L2b
out=head+r'''
typedef struct { int64_t ne, ncq, j, sidx, nce; } E3S;
static uint8_t CLT3[128] __attribute__((aligned(64))); static int clt3_init=0;
static inline void ev3a(const uint8_t *s, const uint64_t *GEV, const uint64_t *GSC, const uint64_t *GPC, int64_t b0, int64_t nblk, E3S *S){
  if(!clt3_init){ for(int i=0;i<128;i++) CLT3[i]=0; CLT3['"']=1; CLT3['{']=2; CLT3['[']=3; CLT3['}']=4; CLT3[']']=5; CLT3['t']=6; CLT3['f']=7; CLT3['n']=8; clt3_init=1; }
  const __m512i CL0=_mm512_load_si512(CLT3), CL1=_mm512_load_si512(CLT3+64);
  const __m512i IOTA=_mm512_set_epi8(63,62,61,60,59,58,57,56,55,54,53,52,51,50,49,48,47,46,45,44,43,42,41,40,39,38,37,36,35,34,33,32,31,30,29,28,27,26,25,24,23,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1,0);
  int64_t ne=S->ne, ncq=S->ncq; if(ne==0) PBW[0]=0;
'''+loop2a.replace("for(int64_t b=0;b<nblk;b++)","for(int64_t b=b0;b<nblk;b++)")+r'''  S->ne=ne; S->ncq=ncq;
}
static inline int ev3b(const uint8_t *s, int64_t *tp, int64_t *QP, int64_t **QR, int *nqp, E3S *S, int fin){
  int64_t ne=S->ne, ncq=S->ncq, sidx=S->sidx, nce=S->nce, j=S->j; int nq=*nqp;
  const __m512i W0=_mm512_setr_epi64(7LL<<56,6LL<<56,1LL<<56,3LL<<56,2LL<<56,4LL<<56,(8LL<<56)|1,8LL<<56), W1=_mm512_setr_epi64(9LL<<56,0,0,0,0,0,0,0);
  const __m512i I0=_mm512_setr_epi64(0,8,1,9,2,10,3,11), I1=_mm512_setr_epi64(4,12,5,13,6,14,7,15);
  int rc=0;
'''+L2b+r'''  out: S->sidx=sidx; S->nce=nce; S->j=j; *nqp=nq; return rc;
}
static inline int64_t ev3c(int64_t *tp, int64_t *st, E3S *S, int64_t *err){
  int64_t ne=S->ne, nce=S->nce;
  if(S->sidx!=S->ncq){ *err=-51; return -1; }
'''+pre+r'''  if(vbad){ *err=-51; return -1; }
'''+part2c+"  return 2*ne;\n}\n"
open('ev3i.h','w').write(out)
s=open('s87.c').read()
s=s.replace('#include "ev3.h"','#include "ev3i.h"')
p1="  for(int64_t base=0; base<=end; base+=512){\n    __m512i P[8]; __mmask64 hiall=0;"
assert s.count(p1)==1
s=s.replace(p1,"  int mode=-1; E3S S3={0,0,0,0,0};\n  for(int64_t cbeg=0; cbeg<=end; cbeg+=CHUNK){ int64_t cend= cbeg+CHUNK<=end ? cbeg+CHUNK : end+1;\n  for(int64_t base=cbeg; base<cend; base+=512){\n    __m512i P[8]; __mmask64 hiall=0;")
old_a="  unsigned long _t2=__rdtsc();\n  if(3*NCONT >= NEVT){\n  for(int64_t base=0; base<=end; base+=512){"
assert s.count(old_a)==1
s=s.replace(old_a,"  if(mode<0) mode= 3*NCONT >= NEVT;\n  if(mode){\n  for(int64_t base=cbeg; base<cend; base+=512){")
i=s.index("  } else {\n  { int64_t err=0; int64_t r=ev3(")
j=s.index("  TEV2+=__rdtsc()-_t2;\n")
s=s[:i]+r'''  } else {
    ev3a(s,GEV,GSC,GPC,cbeg>>6,((cend-1)>>6)+1,&S3);
    int e=ev3b(s,tp,QP,QR,&nq,&S3,cend>end); if(e) return (rr){0,0,(uint64_t)(int64_t)e};
  }
  }
  if(!mode){ int64_t err=0; int64_t r=ev3c(tp,st,&S3,&err); if(r<0) return (rr){0,0,(uint64_t)err}; t=r; cc=2; }
'''+s[j+len("  TEV2+=__rdtsc()-_t2;\n"):]
s=s.replace("unsigned long TEV2;","unsigned long TEV2;\n#ifndef CHUNK\n#define CHUNK 8192\n#endif\n",1)
open('s91.c','w').write(s)
