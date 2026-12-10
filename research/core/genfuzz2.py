# string / utf-8 / escape / whitespace focused fuzzer
import random,os,sys
random.seed(int(sys.argv[2]))
out=sys.argv[1]; os.makedirs(out,exist_ok=True)
N=int(sys.argv[3]); CLEAN=len(sys.argv)>4
def cp():
    r=random.random()
    if r<0.3: return random.randint(0x80,0x7ff)
    if r<0.7: return random.choice([random.randint(0x800,0xffff),random.randint(0x4e00,0x9fff),random.randint(0x800,0xfff),0xd7ff,0xe000,0xfffd,0x800,0x1000,0xd000])
    return random.choice([random.randint(0x10000,0x10ffff),0x10000,0x10ffff,0x40000])
def enc(c):
    if 0xd800<=c<0xe000: c=0xe000
    return chr(c).encode('utf-8')
def string(n):
    b=bytearray()
    while len(b)<n:
        r=random.random()
        if r<0.35: b+=bytes(random.choice(b'abcdefghijklmnop qrstuvwxyz0123456789_-/ .,:;{}[]') for _ in range(random.randint(1,12)))
        elif r<0.75: 
            for _ in range(random.randint(1,12)): b+=enc(cp())
        elif r<0.85: b+=random.choice([b'\\n',b'\\"',b'\\\\',b'\\/',b'\\t',b'\\u00e9',b'\\uD83D\\uDE00',b'\\u0000',b'\\ufffd',b'\\b',b'\\f',b'\\r'])
        elif r<0.9 and not CLEAN: b+=random.choice([b'\\x',b'\\u12',b'\\uZZZZ',b'\\',b'\\U0041',b'\\u12G4'])
        elif not CLEAN: b+=bytes([random.choice([0,1,9,10,13,31,127,128,0xbf,0xc0,0xc1,0xc2,0xdf,0xe0,0xed,0xef,0xf0,0xf4,0xf5,0xff,0xa0,0x9f,0x90])])
    return bytes(b)
def corrupt(b):
    b=bytearray(b)
    for _ in range(random.randint(0,2)):
        if b and random.random()<(0.0 if CLEAN else 0.5):
            p=random.randrange(len(b)); b[p]=random.choice([0x80,0xbf,0xa0,0x9f,0x90,0xc0,0xe0,0xed,0xf0,0xf4,0xff,0x22,0x5c,0x00,0x1f,0x20])
    return bytes(b)
WS=[b'',b' ',b'  ',b'\n',b'\n    ',b'\r\n',b'\t',b'\n\n\n   ',b' \n        \t ',b'\n'+b' '*random.randint(9,60)]
def doc():
    ws=lambda: random.choice(WS)
    pre=bytes(random.choice(b'x') for _ in range(random.randint(0,15)))
    kind=random.random()
    items=[]
    for _ in range(random.randint(1,6)):
        s=corrupt(string(random.choice([0,3,7,8,9,15,16,17,24,31,32,33,40,100,300]))) if random.random()<0.9 else string(2000)
        s=s.replace(b'"',b'\\"') if random.random()<0.0 else s
        items.append(b'"'+s+b'"')
    if kind<0.5:
        return ws()+b'['+(b','+ws()).join(ws()+it for it in items)+ws()+b']'+ws()
    return ws()+b'{'+(b','+ws()).join(ws()+b'"'+pre+b'"'+ws()+b':'+ws()+it for it in items)+ws()+b'}'+ws()
for i in range(N):
    open(f'{out}/s{i:05d}.json','wb').write(doc())
