# Generates the random correctness corpora used in NOTES.md (rand0-5, randp0-5, rando, randmid)
import random,struct
from decimal import Decimal,getcontext
getcontext().prec=60
random.seed(7)
def gen():
    r=random.random(); neg='-' if random.random()<0.5 else ''
    if r<0.15: return neg+str(random.randint(0,9999999))
    nd=random.choice([1,2,3,4,5,6,8,10,12,13,15,16,17,17,17,18]); i=random.choice([0,0,1,2,3,5,7,12])
    ip=str(random.randint(1,10**i-1)) if i else '0'; fd=random.randint(1,max(1,nd)); lz=random.choice([0,0,0,1,2,5,8])
    frac='0'*lz+''.join(random.choice('0123456789') for _ in range(fd))
    if random.random()<0.1: frac=frac.rstrip('0') or '0'
    s=neg+ip+'.'+frac
    if random.random()<0.03: s+=random.choice(['e5','E-3','e+10'])
    return s
for f in range(6):
    sep=random.choice([',',', '])
    open('rand%d.json'%f,'w').write('['+sep.join(gen() for _ in range(60000))+']')
    open('randp%d.json'%f,'w').write('['+sep.join('[%s,%s]'%(gen(),gen()) for _ in range(20000))+']')
open('rando.json','w').write('{'+','.join('"k%d":%s'%(i,gen()) for i in range(50000))+'}')
random.seed(11); out=[]
for _ in range(100000):
    x=10**random.uniform(-3,7)*random.random()
    b=struct.unpack('<q',struct.pack('<d',x))[0]; y=struct.unpack('<d',struct.pack('<q',b+1))[0]
    mid=(Decimal(x)+Decimal(y))/2; s=format(mid,'.%dg'%random.choice([15,16,17,18]))
    if 'E' not in s: out.append(s)
    s2=format(Decimal(x),'.%dg'%random.choice([16,17,18]))
    if 'E' not in s2: out.append(s2)
open('randmid.json','w').write('['+','.join(out)+']')
