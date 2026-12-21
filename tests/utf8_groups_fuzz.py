#!/usr/bin/env python3
"""utf8_groups_fuzz.py BINARY [N] [SEED]: UTF-8 in documents of several 1024-byte groups, with sequences
placed across block (64), half (512) and group (1024) boundaries, checked against Python's decoder."""
import random, subprocess, sys, os, tempfile
b = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 500
r = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
good = [chr(c).encode() for c in (0x80, 0x7FF, 0x800, 0xFFF, 0x1000, 0xD7FF, 0xE000, 0xFFFF, 0x10000, 0x3FFFF,
        0x40000, 0xFFFFF, 0x100000, 0x10FFFF, 0xE9, 0x3042, 0x1F600)]
bad = [b"\xc0\x80", b"\xc1\xbf", b"\xe0\x80\x80", b"\xe0\x9f\xbf", b"\xed\xa0\x80", b"\xed\xbf\xbf",
       b"\xf0\x80\x80\x80", b"\xf0\x8f\xbf\xbf", b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"\xff", b"\x80",
       b"\xc3", b"\xe3\x81", b"\xf0\x9f\x98", b"\xc3\xc3", b"\xe3\x81\x41", b"\xbf"]
path = os.path.join(tempfile.mkdtemp(), "case.json")
diffs = valid = 0
for i in range(n):
    p_bad = r.choice([0.0, 0.0, 0.3, 1.0])
    doc = bytearray(b'["')
    target = r.choice([2048, 3072, 4096])
    while len(doc) < target:
        edge = r.choice([64, 512, 1024]) * r.randint(1, 4)
        if edge > len(doc) + 4:
            doc += b"a" * (edge - len(doc) - r.randint(0, 4))
        s = r.choice(bad) if r.random() < p_bad * 0.2 else r.choice(good)
        doc += s
        if r.random() < 0.3:
            doc += b'", "'
    doc += b'"]'
    data = bytes(doc)
    open(path, "wb").write(data)
    try:
        data.decode("utf-8"); ref = 0; valid += 1
    except UnicodeDecodeError:
        ref = 1
    got = subprocess.run([b, "check", path]).returncode
    if got != ref:
        diffs += 1
        if diffs < 5: print("DIFF", got, ref, len(data))
print(f"{n} cases ({valid} valid), {diffs} disagreements")
sys.exit(1 if diffs else 0)
