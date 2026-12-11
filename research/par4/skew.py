import sys,statistics as st
L=[l.split() for l in open(sys.argv[1]) if l.startswith('TR')]
h=L[0][1:]; rows=[dict(zip(h,map(int,r[1:]))) for r in L[1:]]
ends=[[r['main.frag0done'],r['w1.exported'],r['w2.exported'],r['w3.exported']] for r in rows]
import math
n=len(ends)
mx=[max(e) for e in ends]; mean=[sum(e)/4 for e in ends]
print('n',n,'mean(max-mean) %.0f'%st.mean(a-b for a,b in zip(mx,mean)))
for i,nm in enumerate(['main','w1','w2','w3']):
    d=[e[i]-sum(e)/4 for e in ends]
    print(nm,'bias %.0f sd %.0f'%(st.mean(d),st.pstdev(d)), 'frac last %.2f'%(sum(1 for e in ends if e[i]==max(e))/n))
print('tail: waited->end med',st.median(r['main.end']-r['main.waited'] for r in rows))
