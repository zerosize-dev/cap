#!/usr/bin/env python3
# per-layout number test files: python3 gen_layout_tests.py OUTDIR [count_per_file] [seed]
import sys, os, random
from fractions import Fraction
import struct
out = sys.argv[1]; cnt = int(sys.argv[2]) if len(sys.argv) > 2 else 40000
rnd = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
os.makedirs(out, exist_ok=True)
TERMS = [', ', ',', ' ,', ',\n', ']', ' ]', 'e5,', 'E-3,', 'e0]', '.5,', '..', 'x', ',"a":']
def nxt(x):
    b = struct.unpack('<q', struct.pack('<d', x))[0]
    return struct.unpack('<d', struct.pack('<q', b+1))[0]
def digs(n, mode):
    if mode == 0: return ''.join(rnd.choice('0123456789') for _ in range(n))
    if mode == 1: return '9'*n
    if mode == 2: return '1' + '0'*(n-1)
    if mode == 3: return ''.join(rnd.choice('09') for _ in range(n))
    if mode == 4: return '9'*(n-1) + '8'
    return ''.join(rnd.choice('0123456789') for _ in range(n))
def halfway(I, F):
    lo, hi = 10**(I-1), 10**I
    x = rnd.uniform(lo, hi)
    if I == 1 and rnd.random() < .3: x = rnd.uniform(1, 2)
    y = nxt(x)
    mid = (Fraction(x) + Fraction(y)) / 2
    D = int(round(mid * 10**F)) + rnd.choice([-1, 0, 0, 0, 1])
    s = str(D).rjust(I+F, '0')
    if len(s) != I+F: return None
    return s[:I] + '.' + s[I:]
def num(I, F, z):
    r = rnd.random()
    if r < .25:
        s = halfway(I, F)
        if s and (z < 0 and s[0] != '0'): return s
    mode = rnd.choice([0,0,0,0,1,2,3,4])
    if z >= 0:
        ip = '0'; fp = '0'*z + (str(rnd.randint(1,9)) + digs(F-z-1, mode) if F-z>0 else '')
        fp = fp[:F].ljust(F,'0')
    else:
        d = digs(I+F, mode)
        if d[0] == '0': d = '1' + d[1:]
        ip, fp = d[:I], d[I:]
    return ip + '.' + fp
def main():
    n = 0
    for I in range(1, 5):
        for F in range(1, 18):
            for z in ([-1, 0, 1, 2] if I == 1 else [-1]):
                if z >= 0 and F <= z: continue
                parts = []
                for k in range(cnt):
                    s = num(I, F, z)
                    if rnd.random() < .5: s = '-' + s
                    parts.append(s + rnd.choice(TERMS) if False else s)
                # separators: mostly ", " but sprinkle odd terminators in separate arrays
                body = []
                for s in parts:
                    body.append(s)
                txt = '[' + ', '.join(body) + ']'
                open(f'{out}/L_{I}_{F}_{z}.json', 'w').write(txt)
                # terminator variants file (short docs, many)
                v = []
                for k in range(cnt//20):
                    s = num(I, F, z); t = rnd.choice(TERMS)
                    v.append('[' + ('-' if rnd.random()<.5 else '') + s + t + (']' if not t.endswith(']') else ''))
                open(f'{out}/T_{I}_{F}_{z}.txt.json', 'w').write('\n'.join(v))
                n += 1
    print(n, 'layout families')
main()
