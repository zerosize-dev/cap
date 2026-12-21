#!/usr/bin/env python3
"""UTF-8 in strings: edge code points, overlong forms, surrogates, out-of-range and truncated sequences
and stray bytes, at offsets that make them straddle 64-byte blocks. Accept/reject is compared with
Python's strict UTF-8 decoding, for two parser binaries (say, a change and the build before it).

Usage: utf8_fuzz.py PARSER OTHER_PARSER [CASES] [SEED]"""
import random, subprocess, sys, os, tempfile
new, old = sys.argv[1], sys.argv[2]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
r = random.Random(seed)
edges = [0x80, 0x7FF, 0x800, 0xFFF, 0x1000, 0xD7FF, 0xE000, 0xFFFF, 0x10000, 0x3FFFF, 0x40000, 0x10FFFF, 0x3042, 0x65E5, 0xAC00, 0x1F600]
bad = [b"\xc0\x80", b"\xc1\xbf", b"\xe0\x80\x80", b"\xe0\x9f\xbf", b"\xed\xa0\x80", b"\xed\xbf\xbf", b"\xf0\x80\x80\x80",
       b"\xf0\x8f\xbf\xbf", b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"\xff", b"\x80", b"\xbf", b"\xe3\x81", b"\xf0\x9f\x98", b"\xc3"]
def piece(p_bad):
    t = r.random()
    if t < p_bad:
        return r.choice(bad) if r.random() < 0.7 else bytes([r.randint(0x80, 0xFF)])
    if t < 0.5:
        return chr(r.choice(edges)).encode()
    if t < 0.8:
        cp = r.choice([r.randint(0x80, 0x7FF), r.randint(0x800, 0xD7FF), r.randint(0xE000, 0xFFFF), r.randint(0x10000, 0x10FFFF)])
        return chr(cp).encode()
    return bytes([r.choice(b"abcxyz 019")])
path = os.path.join(tempfile.mkdtemp(), "case.json")
diffs = 0; acc = 0
for i in range(n):
    p_bad = r.choice([0.0, 0.0, 0.01, 0.05, 0.2])
    body = b"a" * r.randint(0, 70) + b"".join(piece(p_bad) for _ in range(r.randint(1, 120)))
    doc = b'["' + body + b'", ' + b"1" * r.randint(0, 3) + b'0]'
    open(path, "wb").write(doc)
    try:
        doc.decode("utf-8"); ref = 0
    except UnicodeDecodeError:
        ref = 1
    a = subprocess.run([new, "check", path]).returncode
    b = subprocess.run([old, "check", path]).returncode
    acc += (ref == 0)
    if a != ref or b != ref:
        diffs += 1
        if diffs < 5: print("DIFF", a, b, ref, doc[:200])
print(f"{n} cases ({acc} valid), {diffs} disagreements")
sys.exit(1 if diffs else 0)
