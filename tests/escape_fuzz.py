#!/usr/bin/env python3
"""Differential fuzz of escapes across 64-byte blocks: documents of a few KiB, strings dense with backslash
runs and escaped quotes at every alignment, some mutated; parser vs Python's json.
Usage: escape_fuzz.py PARSER [CASES] [SEED]"""
import json, os, random, subprocess, sys, tempfile

PIECES = ['\\', '\\\\', '"', '\\"', 'a', 'é', '\n', ' ', 'xy' * 20, '\\' * 7, '"' * 3]

def text(r):
    return "".join(r.choice(PIECES) for _ in range(r.randrange(0, 60)))

def doc(r):
    items = []
    while sum(map(len, items)) < r.randrange(1500, 6000):
        k = r.random()
        if k < 0.6:
            items.append(json.dumps(text(r), ensure_ascii=r.random() < 0.3))
        elif k < 0.8:
            items.append("{" + json.dumps(text(r)) + ":" + json.dumps(text(r)) + "}")
        else:
            items.append(r.choice(["1", "-2.5", "true", "null", "[]", "{}"]))
    return " " * r.randrange(0, 130) + "[" + ",".join(items) + "]"

def mutate(r, b):
    b = bytearray(b)
    for _ in range(r.randrange(1, 3)):
        p = r.randrange(0, len(b))
        op = r.random()
        if op < 0.4:
            b[p:p] = r.choice([b'\\', b'"', b'\\"', b'\\\\'])
        elif op < 0.7:
            del b[p]
        else:
            b[p] = r.choice(b'\\" ,:[]{}a')
    return bytes(b)

def main():
    parser = sys.argv[1]
    cases = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    r = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    canon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "canonical.py")
    d = tempfile.mkdtemp()
    path = os.path.join(d, "c.json")
    bad = 0
    for _ in range(cases):
        b = doc(r).encode()
        if r.random() < 0.4:
            b = mutate(r, b)
        open(path, "wb").write(b)
        p = subprocess.run([sys.executable, "-I", canon, path], capture_output=True)
        ref = p.stdout if p.returncode == 0 else None
        got = subprocess.run([parser, "check", path, "--dump"], capture_output=True)
        if got.returncode not in (0, 1):
            print("CRASH", b[:200]); bad += 1
        elif (ref is None) != (got.returncode != 0) or (ref is not None and got.stdout != ref):
            print("DISAGREE", ref is None, got.returncode, b[:200]); bad += 1
    print(f"{cases} cases, {bad} disagreements")
    sys.exit(1 if bad else 0)

main()
