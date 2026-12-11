#!/usr/bin/env python3
# gen_nl.py OUTDIR [seed] : pretty-printed / string-heavy JSON docs for the newline-anchored parallel path.
import random, sys, os, json
out = sys.argv[1]; seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
R = random.Random(seed)
os.makedirs(out, exist_ok=True)
ESC = ['\\n', '\\\\n', '\\"', '\\\\', '\\/', '\\t', '\\r', '\\u00e9', '\\u0000', '\\ud83d\\ude00', '\\\\\\n', '\\"\\"', ',', ':', '[', '{', '}', ']', ', \\"', '\\",', '\\\\\\"']
WORDS = ['lorem', 'ipsum', 'dolor', 'sit', 'amet', 'café', '日本語', 'x', 'a,b', 'k:v', '[1,2]', '{"a":1}', '"', ' ']
def rstr(maxlen):
    n = R.choice([0, 1, 2, 5, 20, 100, maxlen])
    parts = []
    tot = 0
    while tot < n:
        if R.random() < 0.25:
            e = R.choice(ESC)
            parts.append(e); tot += len(e)
        else:
            w = R.choice(WORDS).replace('\\', '\\\\').replace('"', '\\"')
            parts.append(w); tot += len(w)
    return '"' + ''.join(parts) + '"'
def rnum():
    k = R.random()
    if k < 0.3: return str(R.randint(-1000, 100000))
    if k < 0.5: return '%.*f' % (R.randint(1, 12), R.uniform(-1000, 1000))
    if k < 0.6: return '%.6e' % R.uniform(-1e5, 1e5)
    if k < 0.7: return str(R.randint(-2**63, 2**64 - 1))
    return R.choice(['0', '-0', '1', '0.5', '1e5', '-1E-3', 'true', 'false', 'null'])
BUD = [0]
def gen(depth, sl, style):
    k = R.random()
    BUD[0] -= 1
    if depth <= 0 or k < 0.35 or BUD[0] < 0:
        return R.choice([rstr(sl), rstr(sl), rnum()])
    n = R.choice([0, 1, 2, 3, 5, 9, 20])
    if k < 0.65:
        return [gen(depth - 1, sl, style) for _ in range(n)]
    return {rstr(12)[1:-1] if False else 'k%d_%s' % (i, R.choice(['', 'a"b'.replace('"', '\\"'), 'x\\n'])): gen(depth - 1, sl, style) for i in range(n)}
def dump(v, ind, nl, lvl, mini):
    # custom writer: raw keys already escaped
    if isinstance(v, str):
        return v
    pad = lambda l: ind * l
    sep_nl = '' if mini else nl
    if isinstance(v, list):
        if not v: return '[]'
        if mini or R.random() < 0.03:
            return '[' + ','.join(dump(x, ind, nl, lvl + 1, True) for x in v) + ']'
        return '[' + nl + (',' + nl).join(pad(lvl + 1) + dump(x, ind, nl, lvl + 1, mini) for x in v) + nl + pad(lvl) + ']'
    if not v: return '{}'
    items = list(v.items())
    if mini or R.random() < 0.03:
        return '{' + ','.join('"%s":%s' % (k, dump(x, ind, nl, lvl + 1, True)) for k, x in items) + '}'
    return '{' + nl + (',' + nl).join(pad(lvl + 1) + '"%s": %s' % (k, dump(x, ind, nl, lvl + 1, mini)) for k, x in items) + nl + pad(lvl) + '}'
cnt = 0
def emit(name, s):
    global cnt
    with open(os.path.join(out, name), 'wb') as f:
        f.write(s if isinstance(s, bytes) else s.encode('utf-8'))
    cnt += 1
for i in range(int(sys.argv[3]) if len(sys.argv) > 3 else 120):
    sl = R.choice([30, 200, 2000, int(os.environ.get('SLMAX', 20000))])
    depth = R.choice([2, 3, 4, 5])
    ind = R.choice([' ', '  ', '    ', '\t', ''])
    nl = R.choice(['\n', '\n', '\r\n', '\n\n'])
    BUD[0] = R.choice([20, 100, 400, 2000])
    doc = [gen(depth, sl, 0) for _ in range(R.choice([1, 3, 10, 40]))]
    s = dump(doc, ind, nl, 0, False)
    if R.random() < 0.3: s = s + nl
    if R.random() < 0.2: s = nl + s
    b = s.encode('utf-8')
    emit('v%03d.json' % i, b)
    # invalid variants: raw newline / CR / tab inside a string, random mutation
    if i % 3 == 0 and len(b) > 20:
        # find string interiors
        pos = []
        ins = False; j = 0
        while j < len(b):
            c = b[j]
            if ins:
                if c == 92: j += 2; continue
                if c == 34: ins = False
                else: pos.append(j)
            elif c == 34: ins = True
            j += 1
        if pos:
            for t, ch in enumerate((b'\n', b'\r\n', b'\t', b'\x01')):
                p = R.choice(pos)
                emit('i%03d_%d.json' % (i, t), b[:p] + ch + b[p:])
            # newline at a quote-adjacent place
            p = R.choice(pos)
            emit('i%03d_q.json' % i, b[:p] + b'\n"' + b[p:])
        m = bytearray(b)
        for _ in range(R.choice([1, 2, 5])):
            p = R.randrange(len(m)); m[p] = R.choice([10, 34, 44, 92, 91, 93, 123, 125, 58, 32])
        emit('m%03d.json' % i, bytes(m))
        emit('t%03d.json' % i, b[:R.randrange(1, len(b))])
print(cnt, 'files', out)
