# Random-structure JSON generators used for the mode/predictability study (Round 14).
# g<size>.json: mixed objects/arrays/scalars (NCONT/NEVT ~0.28); c<size>.json: container-heavy (~0.61).
import random, json, sys, os
out_dir=sys.argv[1] if len(sys.argv)>1 else 'gen'; os.makedirs(out_dir,exist_ok=True)
def gval(r,d):
    t=r.random()
    if d>3 or t<0.45:
        u=r.random()
        if u<0.4: return ''.join(r.choice('abcdefghij klmnop') for _ in range(r.randint(1,20)))
        if u<0.75: return r.randint(0,100000)
        if u<0.85: return r.random()*100
        return r.choice([True,False,None])
    if t<0.75: return {('k%d'%r.randint(0,30)):gval(r,d+1) for _ in range(r.randint(1,8))}
    return [gval(r,d+1) for _ in range(r.randint(0,6))]
def cval(r,d):
    t=r.random()
    if d>5 or t<0.25:
        u=r.random()
        if u<0.4: return ''.join(r.choice('abcdefghij') for _ in range(r.randint(1,10)))
        if u<0.8: return r.randint(0,10**9)
        return r.choice([True,None])
    if t<0.6: return {('k%d'%r.randint(0,9)):cval(r,d+1) for _ in range(r.randint(0,3))}
    return [cval(r,d+1) for _ in range(r.randint(0,3))]
for size in [30,100,250,500,1000,2000,4000]:
    r=random.Random(size); out=[]; n=0
    while n<size*1000: x=json.dumps(gval(r,0)); out.append(x); n+=len(x)+1
    open('%s/g%d.json'%(out_dir,size),'w').write('['+','.join(out)+']')
for size in [30,250,1000,4000]:
    r=random.Random(size+7); out=[]; n=0
    while n<size*1000: x=json.dumps(cval(r,0),separators=(',',':')); out.append(x); n+=len(x)+1
    open('%s/c%d.json'%(out_dir,size),'w').write('['+','.join(out)+']')
