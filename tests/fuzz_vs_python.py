#!/usr/bin/env python3
"""Differential fuzz: mutated JSON documents, parser vs Python's json (acceptance and canonical values).
Usage: [FUZZ_PAD=N] fuzz_vs_python.py PARSER [CASES] [SEED]"""
import json, os, random, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ATOMS = [b'"', b'\\', b'\\\\', b'\\"', b'\\u00e9', b'\\ud83d\\ude00', b'\\ud800', b'\\x', b'{', b'}', b'[', b']', b':', b',',
         b' ', b'\n', b'\t', b'\x01', b'\x7f', 'é'.encode(), '日本'.encode(), '😀'.encode(), b'\xc3', b'\xe0\x80\x80',
         b'\xed\xa0\x80', b'\xf4\x90\x80\x80', b'\xc0\xaf', b'\xff', b'true', b'nul', b'1', b'-0', b'1e5', b'.5', b'01', b'1.', b'x']

def doc(r, depth=0):
    k = r.random()
    if depth > 4 or k < 0.3:
        c = r.random()
        if c < 0.4:
            s = "".join(r.choice(['a', 'é', '"', '\\', '\n', '日', '😀', '/', ' ', '\x1f', 'z' * r.randrange(1, 90)]) for _ in range(r.randrange(0, 12)))
            return json.dumps(s, ensure_ascii=r.random() < 0.5)
        if c < 0.7:
            return r.choice(["0", "-1", "3.25", "1e-7", "-2.5E+30", "18446744073709551615", "18446744073709551616",
                             "-9223372036854775808", "-9223372036854775809", "123456789.123456789e-30", "5e-324", "1e308"])
        return r.choice(["true", "false", "null"])
    if k < 0.65:
        return "[" + ",".join(doc(r, depth + 1) for _ in range(r.randrange(0, 5))) + "]"
    return "{" + ",".join(json.dumps("k" * r.randrange(0, 70)) + ":" + doc(r, depth + 1) for _ in range(r.randrange(0, 5))) + "}"

def mutate(r, b):
    b = bytearray(b)
    for _ in range(r.randrange(0, 4)):
        p = r.randrange(0, len(b) + 1)
        op = r.random()
        if op < 0.5:
            b[p:p] = r.choice(ATOMS)
        elif op < 0.8 and b:
            del b[p:p + r.randrange(1, 3)]
        elif b:
            b[min(p, len(b) - 1)] = r.randrange(256)
    return bytes(b)

def python_dump(path):
    p = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "canonical.py"), path],
                       capture_output=True)
    return p.stdout if p.returncode == 0 else None

def main():
    parser = sys.argv[1]
    cases = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    r = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    bad = 0
    d = tempfile.mkdtemp()
    for i in range(cases):
        b = doc(r).encode()
        if r.random() < 0.7:
            b = mutate(r, b)
        # Shift alignment across 64-byte blocks; FUZZ_PAD=3000 also moves documents into 1 KiB groups.
        pad = b" " * r.randrange(0, int(os.environ.get("FUZZ_PAD", "70")))
        b = pad + b
        path = os.path.join(d, "c.json")
        open(path, "wb").write(b)
        ref = python_dump(path)
        got = subprocess.run([parser, "check", path, "--dump"], capture_output=True)
        if got.returncode not in (0, 1):
            print("CRASH", b); bad += 1; continue
        if ref is None:
            # Python rejects (or yields lone surrogates, which we reject by design).
            if got.returncode == 0:
                lone = b"\\ud8" in b.lower() or b"\\udc" in b.lower() or b"\\udb" in b.lower() or b"\\udf" in b.lower()
                if not lone:
                    print("ACCEPTED-BUT-PYTHON-REJECTS", b); bad += 1
            continue
        if got.returncode != 0:
            print("REJECTED-BUT-PYTHON-ACCEPTS", b); bad += 1
        elif got.stdout != ref:
            print("VALUE-MISMATCH", b, got.stdout[:100], ref[:100]); bad += 1
    print(f"{cases} cases, {bad} disagreements")
    sys.exit(1 if bad else 0)

main()
