import re
s=open('s104.c').read()
def block(s,start_pat):
    a=s.index(start_pat); i=s.index('{',a+len(start_pat)-1)
    depth=0; j=i
    while True:
        if s[j]=='{': depth+=1
        elif s[j]=='}':
            depth-=1
            if depth==0: break
        j+=1
    return a,i,j   # a=start of 'if', i=open brace, j=close brace
# UTF
pu="    if(__builtin_expect(hiall!=0 || uhp,0)){"
a,i,j=block(s,pu)
ubody=s[i+1:j]
ufn=r'''
__attribute__((noinline)) static void utf_batch(const uint8_t *s, int64_t L, int64_t end, int64_t base, const uint64_t *HB, int uhp, const uint8_t *tb, const uint8_t *zb, __m512i *uerrp){
  const __m512i T1H=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U1H)), T1L=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U1L)), T2H=_mm512_broadcast_i32x4(_mm_loadu_si128((const __m128i*)U2H)), m15=_mm512_set1_epi8(15);
  __m512i uerr=*uerrp;
'''+ubody+"\n  *uerrp=uerr;\n}\n"
s=s[:a]+"    if(__builtin_expect(hiall!=0 || uhp,0)) utf_batch(s,L,end,base,HB,uhp,tb,zb,&uerr);"+s[j+1:]
# escapes
pe_="    if(__builtin_expect(_mm512_test_epi64_mask(bs,bs) || pe,0)){"
a,i,j=block(s,pe_)
ebody=s[i+1:j]
efn=r'''
__attribute__((noinline)) static __m512i esc_batch(__m512i bs, uint64_t *pep, int64_t base, int64_t end, int64_t L, const uint8_t *s, const uint8_t *tb, uint64_t *gbp, int64_t *needlowp){
  const uint64_t EVEN=0x5555555555555555ULL; uint64_t pe=*pep, gb=*gbp; int64_t needlow=*needlowp; __m512i esc;
  const __m512i ETL=_mm512_load_si512(ETT), ETH=_mm512_load_si512(ETT+64);
'''+ebody+"\n  *pep=pe; *gbp=gb; *needlowp=needlow; return esc;\n}\n"
s=s[:a]+"    if(__builtin_expect(_mm512_test_epi64_mask(bs,bs) || pe,0)) esc=esc_batch(bs,&pe,base,end,L,s,tb,&gb,&needlow);"+s[j+1:]
k=s.index("static uint64_t GBUF[3<<18]")
s=s[:k]+ufn+efn+s[k:]
open('s109.c','w').write(s)
