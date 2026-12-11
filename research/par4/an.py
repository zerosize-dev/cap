import sys
L=[l.split() for l in open(sys.argv[1]) if l.startswith('TR')]
h=L[0][1:]; rows=[dict(zip(h,map(int,r[1:]))) for r in L[1:]]
keys=sys.argv[2].split(',') if len(sys.argv)>2 else ['main.go','main.frag0done','main.waited','main.stitched','main.done2','main.joined','main.end','w1.parsed','w1.exported','w1.gotbase','w1.copiedout','w1.exit','w2.exported','w2.gotbase','w2.copiedout','w2.exit','w3.exported','w3.gotbase','w3.copiedout','w3.exit']
print(' '.join(k.replace('main.','m.')[-7:].rjust(7) for k in keys))
n=int(sys.argv[3]) if len(sys.argv)>3 else 20
rows.sort(key=lambda r:r['main.end'])
for r in rows[len(rows)//2-n//2: len(rows)//2+n//2]: print(' '.join(str(r[k]).rjust(7) for k in keys))
