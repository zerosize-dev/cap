#!/usr/bin/env python3
# whitespace fuzz: valid-shaped documents with random runs of whitespace (and a few illegal control bytes) between tokens
import random, sys, os
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
random.seed(1234)
GOOD = [' ', ' ', ' ', '\n', '\r', '\t']
BAD = ['\x0b', '\x0c', '\x00', '\x01', '\x1f', '\xa0']
def ws(bad):
    r = random.random()
    if r < 0.45: return ''
    if r < 0.6: return ' '
    n = random.choice([1, 2, 3, 5, 8, 9, 15, 24, 25, 31, 33, 40, 47, 49, 60, 70])
    pat = random.random()
    if pat < 0.4:
        s = random.choice(['\n', '\r\n', ' \n', ',\n'][:3]) + ' ' * n
    elif pat < 0.6:
        s = ' ' * random.randint(0, 20) + '\n' + ' ' * n + '\n' + ' ' * random.randint(0, 20)
    else:
        s = ''.join(random.choice(GOOD) for _ in range(n))
    if bad and random.random() < 0.003:
        i = random.randint(0, len(s)); s = s[:i] + random.choice(BAD) + s[i:]
    return s
def val(d, bad):
    r = random.random()
    if d > 4 or r < 0.3:
        return random.choice(['1', '-12.5', '"ab c"', 'true', 'false', 'null', '12345678901', '0.25', '"x"', '[]', '{}'])
    if r < 0.65:
        n = random.randint(0, 6)
        return '[' + ws(bad) + (',' + ws(bad)).join(val(d + 1, bad) + ws(bad) for _ in range(n)).replace(ws(bad), '') + ws(bad) + ']' if False else '[' + ws(bad) + (ws(bad) + ',' + ws(bad)).join(val(d + 1, bad) for _ in range(n)) + ws(bad) + ']'
    n = random.randint(0, 5)
    return '{' + ws(bad) + (ws(bad) + ',' + ws(bad)).join('"k%d"' % i + ws(bad) + ':' + ws(bad) + val(d + 1, bad) for i in range(n)) + ws(bad) + '}'
for i in range(600):
    bad = i % 3 == 2
    doc = ws(bad) + val(0, bad) + ws(bad)
    open('%s/ws%04d.json' % (out, i), 'w', encoding='latin-1').write(doc)
print('ok')
