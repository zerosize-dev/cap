import sys,statistics as st
L=[l.split() for l in open(sys.argv[1]) if l.startswith('TR')]
h=L[0][1:]; rows=[dict(zip(h,map(int,r[1:]))) for r in L[1:]]
def f(r):
    ends=[r['main.frag0done'],r['w1.exported'],r['w2.exported'],r['w3.exported']]
    T2=max(ends); T3=max(r['w%d.gotbase'%w] for w in (1,2,3)); T4=r['main.done2']; T5=r['main.end']
    cop=[r['w%d.copiedout'%w] for w in (1,2,3)]
    return dict(head=r['main.go'], parse=T2-r['main.go'], hand=T3-T2, copyout=max(cop)-T3, post=T5-max(cop), total=T5, skew=T2-sum(ends)/4)
cols=['head','parse','skew','hand','copyout','post','total']
print(' '.join(c.rjust(8) for c in cols))
D=[f(r) for r in rows]
for nm,fn in (('median',st.median),('mean',st.mean)):
    print(' '.join(('%8.0f'%fn([d[c] for d in D])) for c in cols), nm)
