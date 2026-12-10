#!/usr/bin/env python3
# hard decimal cases: halfway points / points around powers of two / powers of ten, printed with 15..19 significant digits
import random, struct, sys, os
from decimal import Decimal, getcontext
getcontext().prec = 100
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
random.seed(99)
def nxt(x, d):
    b = struct.unpack('<q', struct.pack('<d', x))[0]
    return struct.unpack('<d', struct.pack('<q', b + d))[0]
vals = []
for _ in range(60000):
    kind = random.random()
    if kind < 0.3:
        x = 2.0 ** random.randint(-40, 40)
    elif kind < 0.5:
        x = float(10 ** random.randint(0, 12)) * random.choice([1, 1, 1.5, 2.5, 5])
    else:
        x = 10 ** random.uniform(-8, 14) * random.random()
    for dlt in (-1, 0, 1):
        y = nxt(x, dlt); z = nxt(y, 1)
        mid = (Decimal(y) + Decimal(z)) / 2
        vals.append(mid)
        vals.append(Decimal(y))
        vals.append(mid + (Decimal(z) - Decimal(y)) * Decimal(random.choice([1, -1])) / Decimal(10 ** random.randint(3, 12)))
docs = []
for v in vals:
    p = random.choice([15, 16, 17, 18, 19])
    s = format(v, '.%dg' % p)
    if 'E' in s or 'e' in s or '.' not in s: continue
    ip = s.lstrip('-').split('.')[0]
    if len(ip) > 7: continue
    docs.append(s)
random.shuffle(docs)
n = len(docs) // 3
for f in range(3):
    open('%s/hard%d.json' % (out, f), 'w').write('[' + ','.join(docs[f*n:(f+1)*n]) + ']')
print(len(docs))
