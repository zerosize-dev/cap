#!/usr/bin/env python3
# Random number corpora for correctness of the number path (compared against the current src/cap.rls by cmp).
import random, struct, os, sys
from decimal import Decimal, getcontext
getcontext().prec = 80
out = sys.argv[1] if len(sys.argv) > 1 else 'out/rnd'
os.makedirs(out, exist_ok=True)
random.seed(20240607)
D = '0123456789'

def digits(n, nz=False):
    s = ''.join(random.choice(D) for _ in range(n))
    if nz and n and s[0] == '0':
        s = random.choice('123456789') + s[1:]
    return s

def gen():
    r = random.random()
    neg = '-' if random.random() < 0.4 else ''
    if r < 0.25:                                   # integers, all lengths
        n = random.choice([1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 16, 17, 18, 19, 20, 21])
        s = digits(n, True) if n > 1 or random.random() < 0.7 else '0'
        if random.random() < 0.02: s = '0' + s       # leading zero (invalid -> error)
        return neg + s
    ic = random.choice([1, 1, 1, 1, 2, 2, 3, 4, 5, 7, 8, 9, 12, 16, 17, 20])
    ip = '0' if random.random() < 0.3 else digits(ic, True)
    fn = random.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 15, 16, 17, 17, 17, 18, 19, 20, 22, 25])
    lz = random.choice([0, 0, 0, 0, 1, 2, 5, 8, 15])
    fr = '0' * lz + digits(fn)
    if random.random() < 0.1: fr = fr.rstrip('0') or '0'
    s = neg + ip + '.' + fr
    q = random.random()
    if q < 0.04: s += random.choice(['e5', 'E-3', 'e+10', 'e0', 'E308', 'e-320', 'e400', 'e-', 'e'])
    elif q < 0.05: s = neg + ip + '.'                    # error: no fraction digits
    return s

seps = [',', ', ', ',\n', ' , ', ',\t']
for f in range(12):
    sep = random.choice(seps)
    open('%s/flat%d.json' % (out, f), 'w').write('[' + sep.join(gen() for _ in range(40000)) + ']')
for f in range(6):
    open('%s/pair%d.json' % (out, f), 'w').write('[' + ','.join('[%s,%s]' % (gen(), gen()) for _ in range(15000)) + ']')
open('%s/obj.json' % out, 'w').write('{' + ','.join('"k%d":%s' % (i, gen()) for i in range(40000)) + '}')
# values with a clean (valid) shape only, so that parse succeeds across the whole file and every number is verified
def clean():
    s = gen()
    while True:
        try:
            float(s)
            if s[0:1] == '0' and s[1:2].isdigit(): raise ValueError
            if s[0:2] == '-0' and s[2:3].isdigit(): raise ValueError
            if s.endswith('.') or s.endswith('e') or s.endswith('-'): raise ValueError
            return s
        except ValueError:
            s = gen()
for f in range(10):
    open('%s/clean%d.json' % (out, f), 'w').write('[' + random.choice(seps).join(clean() for _ in range(50000)) + ']')
# near-halfway decimal strings (round-to-nearest-even boundaries) and exact representations
random.seed(11)
o = []
for _ in range(150000):
    x = 10 ** random.uniform(-6, 12) * random.random()
    b = struct.unpack('<q', struct.pack('<d', x))[0]
    y = struct.unpack('<d', struct.pack('<q', b + 1))[0]
    mid = (Decimal(x) + Decimal(y)) / 2
    for p in (random.choice([15, 16, 17, 18, 19]),):
        s = format(mid, '.%dg' % p)
        if 'E' not in s and 'e' not in s: o.append(s)
        s2 = format(Decimal(x), '.%dg' % random.choice([16, 17, 18, 19]))
        if 'E' not in s2 and 'e' not in s2: o.append(s2)
        # +-1 in the last digit of the midpoint
        s3 = format(mid, '.%dg' % p)
        if '.' in s3 and 'e' not in s3:
            ip, fp = s3.split('.')
            if fp.isdigit() and int(fp) > 0:
                fp2 = str(int(fp) + random.choice([-1, 1])).zfill(len(fp))
                if len(fp2) == len(fp): o.append(ip + '.' + fp2)
for f in range(4):
    random.shuffle(o)
    open('%s/mid%d.json' % (out, f), 'w').write('[' + ','.join(('-' if random.random() < 0.3 else '') + v for v in o[:100000]) + ']')
# tiny documents: numbers at the very end of the buffer (every length / alignment)
random.seed(5)
tiny = []
for i in range(3000):
    tiny.append(gen())
os.makedirs(out + '/tiny', exist_ok=True)
for i, s in enumerate(tiny):
    open('%s/tiny/t%04d.json' % (out, i), 'w').write(s)
for i, s in enumerate(tiny[:1500]):
    open('%s/tiny/a%04d.json' % (out, i), 'w').write('[' + s + ']')
    open('%s/tiny/o%04d.json' % (out, i), 'w').write('{"a":' + s + '}')
    open('%s/tiny/s%04d.json' % (out, i), 'w').write(' ' * (i % 9) + s + ' ')
print('done')
