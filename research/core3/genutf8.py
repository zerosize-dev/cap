import random, os, sys
random.seed(int(sys.argv[1]) if len(sys.argv)>1 else 1)
out='out/utf8fuzz'; os.makedirs(out,exist_ok=True)
def seq():
    r=random.random()
    if r<0.25: return bytes([random.choice(b'abcXYZ019 _-.')])
    if r<0.45: return chr(random.randint(0x80,0x7ff)).encode()
    if r<0.65:
        cp=random.randint(0x800,0xffff)
        if 0xd800<=cp<=0xdfff: cp=0x4e2d
        return chr(cp).encode()
    if r<0.78: return chr(random.randint(0x10000,0x10ffff)).encode()
    if r<0.86:  # overlongs / boundary lead bytes
        return random.choice([b'\xc0\x80',b'\xc1\xbf',b'\xe0\x80\x80',b'\xe0\x9f\xbf',b'\xf0\x80\x80\x80',b'\xf0\x8f\xbf\xbf',b'\xe0\xa0\x80',b'\xf0\x90\x80\x80'])
    if r<0.91:  # surrogates, > U+10FFFF
        return random.choice([b'\xed\xa0\x80',b'\xed\xbf\xbf',b'\xed\x9f\xbf',b'\xf4\x90\x80\x80',b'\xf4\x8f\xbf\xbf',b'\xf5\x80\x80\x80',b'\xf8\x88\x80\x80\x80',b'\xff',b'\xfe'])
    if r<0.96:  # random junk bytes
        return bytes([random.randint(0x80,0xff) for _ in range(random.randint(1,4))])
    # truncated sequences
    s=chr(random.choice([0xe9,0x4e2d,0x1f600,0x10348])).encode()
    return s[:random.randint(1,len(s)-1)]
n=0
for i in range(int(sys.argv[2]) if len(sys.argv)>2 else 12000):
    k=random.randint(1,30)
    body=b''.join(seq() for _ in range(k))
    pad=b'a'*random.randint(0,9)
    mode=random.random()
    if mode<0.7: doc=b'["'+pad+body+b'"]'
    elif mode<0.8: doc=b'{"'+pad+body+b'":"'+body+b'"}'
    elif mode<0.9: doc=b'["'+pad+body            # truncated at buffer end
    else: doc=b'["'+pad+body+b'\\u00e9'+body+b'"]'
    open(f'{out}/f{i:05d}.json','wb').write(doc)
print('done')
