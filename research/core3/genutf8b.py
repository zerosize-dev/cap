import random, os, sys
random.seed(7)
out='out/utf8fuzz2'; os.makedirs(out,exist_ok=True)
def valid():
    r=random.random()
    if r<0.3: return bytes([random.choice(b'abc XYZ019,.')])
    if r<0.65: return chr(random.randint(0x80,0x7ff)).encode()
    if r<0.85:
        cp=random.randint(0x800,0xffff)
        if 0xd800<=cp<=0xdfff: cp=0x4e2d
        return chr(cp).encode()
    return chr(random.randint(0x10000,0x10ffff)).encode()
for i in range(4000):
    k=random.choice([3,8,20,100,600])
    body=bytearray(b''.join(valid() for _ in range(k)))
    if random.random()<0.5 and body:
        j=random.randrange(len(body)); body[j]=random.choice([0x80,0xbf,0xc0,0xc1,0xf5,0xff,0x00,0x22,0x5c,0x0a,random.randint(0,255)])
    pad=b'x'*random.randint(0,15)
    doc=b'["'+pad+bytes(body)+b'"]' if random.random()<0.9 else b'["'+pad+bytes(body)
    open(f'{out}/g{i:05d}.json','wb').write(doc)
