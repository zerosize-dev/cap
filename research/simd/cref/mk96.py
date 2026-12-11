s=open('s94.c').read()
a=s.index("  if(3*NCONT >= NEVT){\n")
b=s.index("  } else {\n  { int64_t err=0; int64_t r=ev3(")
loop=s[a+len("  if(3*NCONT >= NEVT){\n"):b]
loop=loop.replace("return (rr){0,0,(uint64_t)-40};","{ ERR=-40; goto out; }").replace("return (rr){71,0,0};","{ ERR=71; goto out; }")
for k in ["-10","-12","-14"]:
    loop=loop.replace("return (rr){0,0,(uint64_t)%s};"%k,"{ ERR=%s; goto out; }"%k)
loop=loop.replace("if(e) return (rr){0,0,(uint64_t)(int64_t)e};","if(e){ ERR=e; goto out; }")
assert "return" not in loop, loop[loop.index("return")-200:loop.index("return")+50]
fn=r'''
typedef struct { int64_t t,d,sslot,cc,inc; uint64_t bad; int nq; } EVS;
__attribute__((noinline)) static int64_t evloop(const uint8_t *s, int64_t end, const uint64_t *GEV, const uint64_t *GSC, const uint64_t *GPC, int64_t *tp, int64_t *st, size_t stl, int64_t *QP, int64_t **QR, EVS *E){
  int64_t t=E->t,d=E->d,sslot=E->sslot,cc=E->cc,inc=E->inc; uint64_t bad=E->bad; int nq=E->nq; int64_t ERR=0;
'''+loop+r'''  out: E->t=t; E->d=d; E->sslot=sslot; E->cc=cc; E->inc=inc; E->bad=bad; E->nq=nq; return ERR;
}
'''
s=s[:a]+"  if(3*NCONT >= NEVT){\n  { EVS E={t,d,sslot,cc,inc,bad,nq}; int64_t er=evloop(s,end,GEV,GSC,GPC,tp,st,stl,QP,QR,&E); t=E.t; d=E.d; sslot=E.sslot; cc=E.cc; inc=E.inc; bad=E.bad; nq=E.nq;\n    if(er==71) return (rr){71,0,0}; if(er) return (rr){0,0,(uint64_t)er}; }\n"+s[b:]
i=s.index("static uint64_t GBUF[3<<18]")
s=s[:i]+fn+s[i:]
open('s96.c','w').write(s)
