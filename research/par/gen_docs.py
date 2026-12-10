#!/usr/bin/env python3
# gen_docs.py OUTDIR N SEED : random valid JSON documents (plus mutated variants) rich in boundary-sensitive constructs.
import json, random, sys, os
out, N, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
R = random.Random(seed)
os.makedirs(out, exist_ok=True)
STR_ATOMS = ['a', 'b', 'xyz', ',', ':', '[', ']', '{', '}', ' ', '\\"', '\\\\', '\\n', '\\t', '\\u00e9', '\\ud83d\\ude00', '\\/', 'é', '日本', '😀', '"', ',,', '":', '\\\\\\"', '1', '-', 'e5', 'true', 'null']
def rstr():
    s = ''.join(R.choice(STR_ATOMS) for _ in range(R.randint(0, 6)))
    s = s.replace('"', '\\"') if False else s
    # make sure a bare " from atoms is escaped
    out_ = []
    for i, ch in enumerate(s):
        out_.append(ch)
    t = ''.join(out_)
    # fix: replace unescaped quotes
    res = []
    i = 0
    while i < len(t):
        c = t[i]
        if c == '\\':
            if i + 1 < len(t):
                res.append(t[i:i+2]); i += 2; continue
            res.append('\\\\'); i += 1; continue
        if c == '"':
            res.append('\\"'); i += 1; continue
        res.append(c); i += 1
    t = ''.join(res)
    # validate \u escapes are complete (atoms are complete) -> ok
    return '"' + t + '"'
NUMS = ['0', '-0', '1', '-1', '12345', '123456789012345678', '18446744073709551615', '18446744073709551616', '-9223372036854775808',
        '0.5', '-0.25', '3.14159', '1e5', '1E-5', '1.5e+10', '2.2250738585072014e-308', '1.7976931348623157e308', '123456789.123456789', '0.000001', '9007199254740993', '1.00000000000000000001']
def rnum():
    if R.random() < 0.5:
        return R.choice(NUMS)
    if R.random() < 0.5:
        return str(R.randint(-10**R.randint(1, 12), 10**R.randint(1, 12)))
    return repr(R.uniform(-1e3, 1e3)) if R.random() < 0.5 else '%.*f' % (R.randint(1, 17), R.uniform(-100, 100))
def ws():
    return R.choice(['', '', '', ' ', '\n', ' \n  ', '\t', '\r\n'])
def val(d):
    r = R.random()
    if d > 0 and r < 0.30:
        n = R.choice([0, 1, 2, 3, 5, 8])
        return '[' + ws() + (',' + ws()).join(val(d - 1) for _ in range(n)) + ws() + ']'
    if d > 0 and r < 0.55:
        n = R.choice([0, 1, 2, 4, 6])
        return '{' + ws() + (',' + ws()).join(rstr() + ws() + ':' + ws() + val(d - 1) for _ in range(n)) + ws() + '}'
    if r < 0.70:
        return rstr()
    if r < 0.92:
        return rnum()
    return R.choice(['true', 'false', 'null'])
def doc(maxd, minlen):
    while True:
        d = ws() + val(maxd) + ws()
        if len(d) >= minlen:
            return d
        if R.random() < 0.3:
            d = '[' + ','.join(val(maxd) for _ in range(R.randint(3, 20))) + ']'
            if len(d) >= minlen:
                return d
docs = []
for i in range(N):
    kind = R.random()
    if kind < 0.5: docs.append(doc(R.randint(2, 6), R.randint(20, 200)))
    elif kind < 0.9: docs.append(doc(R.randint(3, 9), R.randint(200, 1200)))
    else:
        # array-of-records / numeric heavy
        n = R.randint(20, 120)
        docs.append('[' + ',\n'.join(R.choice([rnum(), '[' + ','.join(rnum() for _ in range(R.randint(1, 4))) + ']', '{"k":' + rstr() + ',"v":' + rnum() + '}']) for _ in range(n)) + ']')
for i, d in enumerate(docs):
    data = d.encode('utf-8')
    json.loads(d)   # must be valid
    open(f'{out}/v{i:05d}.json', 'wb').write(data)
    # mutated variants (usually invalid)
    for m in range(2):
        b = bytearray(data)
        for _ in range(R.randint(1, 3)):
            if not b: break
            j = R.randrange(len(b)); op = R.random()
            if op < 0.4: b[j] = R.choice(b',:[]{}"\\ 0-.e')
            elif op < 0.7: del b[j]
            else: b.insert(j, R.choice(b',:[]{}"\\ 0'))
        open(f'{out}/m{i:05d}_{m}.json', 'wb').write(bytes(b))
print(len(docs), 'docs')
