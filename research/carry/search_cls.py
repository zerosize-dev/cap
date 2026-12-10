# search lane-safe 2/3-op byte-class tests flagging all 6 JSON structurals {,:[]{}} and none of the valid
# outside-string bytes (ws, quote, digits, + - . e E, true/false/null letters).  x = L = w & 0x7f.. (hibit clear) available for free.
import itertools
S = [0x2c,0x3a,0x5b,0x5d,0x7b,0x7d]
N = [9,10,13,32,0x22,0x2b,0x2d,0x2e,*range(0x30,0x3a),0x45,0x65,0x61,0x66,0x6c,0x6e,0x72,0x73,0x74,0x75]
def ok(f):
    fl = [f(b) for b in S]; nl = [f(b) for b in N]
    return (all(fl) and not any(nl)) or (not any(fl) and all(nl))
def hb(v): return (v >> 7) & 1
found = []
for m in range(128):
    for a in range(256):
        if ok(lambda b: hb(((b & m) + a) & 0xff) if (b & m) + a < 256 else None): pass
res = {}
def lanesafe(expr_max): return expr_max < 256
fams = {
 '(x&m)+a': lambda m,a: (lambda b: (b & m) + a),
 '(x^k)+a': lambda k,a: (lambda b: (b ^ k) + a),
 '(x|o)+a': lambda o,a: (lambda b: (b | o) + a),
 'a-(x&m)': lambda m,a: (lambda b: a - (b & m)),
 'a-(x^k)': lambda k,a: (lambda b: a - (b ^ k)),
 'a-(x|o)': lambda o,a: (lambda b: a - (b | o)),
}
print("2-op (from L):")
cnt = 0
for name, mk in fams.items():
    for p in range(128):
        for a in range(256):
            f = mk(p, a)
            vals = [f(b) for b in range(128)]
            if min(vals) < 0 or max(vals) > 255: continue     # lane must not carry/borrow out
            if ok(lambda b: (f(b) >> 7) & 1):
                cnt += 1
                if cnt <= 12: print(" ", name, hex(p), hex(a))
print(" total 2-op hits:", cnt)
print("3-op (from L): ((x^k)&m)+a, ((x|o)&m)+a, ((x&m)^k)+a, ((x&m)|o)+a, a-((x^k)&m):")
cnt = 0; ex = []
for k in range(128):
    for m in range(1,128):
        for a in range(256):
            for name, g in (('((x^k)&m)+a', lambda b: ((b ^ k) & m) + a), ('a-((x^k)&m)', lambda b: a - ((b ^ k) & m)), ('((x&m)^k)+a', lambda b: ((b & m) ^ k) + a), ('((x|k)&m)+a', lambda b: ((b | k) & m) + a)):
                vals = [g(b) for b in range(128)]
                if min(vals) < 0 or max(vals) > 255: continue
                if ok(lambda b: (g(b) >> 7) & 1):
                    cnt += 1
                    if len(ex) < 8: ex.append((name, hex(k), hex(m), hex(a)))
print(" total 3-op hits:", cnt, ex)
