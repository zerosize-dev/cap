#!/usr/bin/env python3
# exhaustive/random short number-shaped documents over a small alphabet -> one doc per line
import itertools, random, sys
out = sys.argv[1]
random.seed(3)
alpha = '019-+.eE '
docs = []
for L in range(1, 6):
    for t in itertools.product(alpha, repeat=L):
        s = ''.join(t)
        docs.append(s); docs.append('[' + s + ']'); docs.append('[' + s + ',1]'); docs.append('{"a":' + s + '}')
random.shuffle(docs)
# longer random ones with long digit runs
al2 = '0123456789'
for _ in range(300000):
    n1 = random.choice([1, 2, 3, 5, 7, 8, 9, 12, 15, 16, 17, 18, 19, 20, 22])
    s = ''.join(random.choice(al2) for _ in range(n1))
    r = random.random()
    if r < 0.5:
        n2 = random.choice([1, 2, 3, 6, 7, 8, 9, 15, 16, 17, 19, 21])
        s += '.' + ''.join(random.choice(al2) for _ in range(n2))
    if random.random() < 0.15: s += random.choice(['e', 'E', 'e5', 'E-7', 'e+', '.', '.5', 'x', ' ', 'e10x'])
    if random.random() < 0.3: s = '-' + s
    pre = random.choice(['', '[', '[1,', '{"k":', ' ', '[ '])
    post = random.choice(['', ']', ',2]', '}', ' ', '\n'])
    docs.append(pre + s + post)
open(out, 'w').write('\n'.join(docs) + '\n')
print(len(docs))
