import random,os,sys
random.seed(7)
out='out/adv'
n=0
def w(s):
    global n
    open(f'{out}/a{n:05d}.json','wb').write(s if isinstance(s,bytes) else s.encode('latin1')); n+=1
alpha=['a','b','ab','é','\\n','\\"','\\u0041','\\\\','x']
def rkey(maxlen):
    L=random.randint(0,maxlen)
    # small alphabet to force shared prefixes; occasionally escapes/utf8
    s=''
    while len(s)<L:
        r=random.random()
        if r<0.85: s+=random.choice('ab')
        else: s+=random.choice(['é','\\n','\\"','\\u0041','\\\\','中','\\/'])
    return s
def ws():
    return random.choice(['','',' ','  ','\n','\n    ',' \t','\r\n'])
for it in range(3000):
    ks=[rkey(random.choice([3,10,16,23,26])) for _ in range(random.randint(1,6))]
    parts=[]
    pad=random.randint(0,15)
    for o in range(random.randint(2,12)):
        kk=[random.choice(ks) if random.random()<.8 else rkey(26) for _ in range(random.randint(1,6))]
        parts.append('{'+ws()+','.join(ws()+'"'+k+'"'+random.choice(['',' ','','\n'])+':'+random.choice(['',' '])+random.choice(['1','"v"','null','[]','{}','true']) for k in kk)+ws()+'}')
    doc=' '*pad+'['+','.join(parts)+']'
    r=random.random()
    if r<.15:   # truncate (keys at buffer end)
        doc=doc[:random.randint(1,len(doc))]
    elif r<.3:  # corrupt one byte
        i=random.randrange(len(doc)); doc=doc[:i]+random.choice(['"',':','\\','\x01','\x00','\x80','}',' '])+doc[i+1:]
    w(doc.encode('utf-8','surrogatepass') if random.random()<.9 else doc.encode('latin1','replace'))
# deterministic: same prefix, different suffix, at every alignment, lengths 1..26
base='abcdefghijklmnopqrstuvwxyz'
for pad in range(8):
    for L in range(0,27):
        k=base[:L]
        for k2 in {base[:L-1]+'Z' if L else 'Z', base[:L]+'Z', base[:max(L-1,0)], base[:L].upper()}:
            w(' '*pad+'[{"%s":1},{"%s":2},{"%s":3},{"%s":4}]'%(k,k2,k,k2))
# invalid after valid: same bytes but control char / bad utf8 inside
for pad in range(8):
    for L in range(1,24):
        k=base[:L]
        for bad in ['\x01','\x1f','\xc3(','\xff','\\q','\\u12G4']:
            w((' '*pad+'[{"%s":1},{"%s%s":2},{"%s":3}]'%(k,k[:L//2],bad+k[L//2:],k)).encode('latin1'))
# keys at buffer end
for L in range(0,30):
    k=base[:L]
    for tail in ['":1}','":','"','":1','\\','":1}]']:
        w('{"%s":1,"%s%s'%(k,k,tail))
        w('[{"%s":1},{"%s%s'%(k,k,tail))
print(n,'files')
