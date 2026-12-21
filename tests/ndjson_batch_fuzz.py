#!/usr/bin/env python3
"""Differential test of batched NDJSON parsing: `json_cli check-ndjson` parses every line alone and again
with stage 1 run over a window of lines at a time, and requires the same canonical form (or refusal) for
each line. The lines are JSONTestSuite documents on one line, twitter statuses, citm and canada pieces,
with odd whitespace, and at a rate that varies by round invalid suite documents and byte-level mutations (quotes, backslashes, control and high bytes), so that
both accepted and refused windows occur.
Usage: ndjson_batch_fuzz.py JSON_CLI [ROUNDS] [SEED]"""
import json, os, random, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SUITE = os.path.join(ROOT, "third_party/JSONTestSuite/test_parsing")
DATA = os.path.join(ROOT, "bench/data")


def corpus():
    """Valid documents, and the suite's invalid ones apart."""
    docs, invalid = [], []
    for name in sorted(os.listdir(SUITE)):
        b = open(os.path.join(SUITE, name), "rb").read().strip(b" \t\r\n")
        if b and b"\n" not in b and b"\r" not in b:
            (invalid if name.startswith("n_") else docs).append(b)
    tw = json.load(open(os.path.join(DATA, "twitter.json"), encoding="utf-8"))
    for st in tw["statuses"]:
        docs.append(json.dumps(st, ensure_ascii=False).encode())
        docs.append(json.dumps(st, ensure_ascii=True).encode())
    citm = json.load(open(os.path.join(DATA, "citm_catalog.json")))
    for k, v in list(citm["events"].items())[:200]:
        docs.append(json.dumps({k: v}, separators=(",", ":")).encode())
    canada = json.load(open(os.path.join(DATA, "canada.json")))
    for ring in canada["features"][0]["geometry"]["coordinates"][:40]:
        docs.append(json.dumps(ring[:300]).encode())
    for x in ["0", "-1.5e300", "true", "null", '""', '"\\u00e9\\ud83d\\ude00"', "[]", "{}", "[[[[]]]]"]:
        docs.append(x.encode())
    return docs, invalid


def mutate(rng, b):
    b = bytearray(b)
    for _ in range(rng.randint(1, 3)):
        if not b:
            break
        i = rng.randrange(len(b))
        op = rng.randrange(5)
        if op == 0:
            b[i] = rng.choice(b'"\\{}[],: 0a\x01\x7f')
        elif op == 1:
            b.insert(i, rng.choice(b'"\\'))
        elif op == 2:
            b[i:i] = rng.choice([b"\xc3", b"\xe3\x81", b"\xf0\x9f\x98", b"\xed\xa0\x80", b"\xff", b"\\u"])
        elif op == 3:
            del b[i]
        else:
            b[i:i] = b"\t"
    return bytes(b)


def make(rng, docs, invalid, lines, mutation_rate):
    out = []
    for _ in range(lines):
        d = rng.choice(invalid if rng.random() < mutation_rate else docs)
        if rng.random() < mutation_rate:
            d = mutate(rng, d)
        if rng.random() < 0.1:
            d = b" " * rng.randint(1, 70) + d + b"\t" * rng.randint(0, 3)
        out.append(d.replace(b"\n", b" "))
    return b"\n".join(out) + b"\n"


def main():
    cli = sys.argv[1]
    rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 8259)
    docs, invalid = corpus()
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "t.ndjson")
        for r in range(rounds):
            rate = [0.0, 0.0005, 0.005, 0.05, 0.5][r % 5]
            open(path, "wb").write(make(rng, docs, invalid, rng.randint(200, 3000), rate))
            res = subprocess.run([cli, "check-ndjson", path], capture_output=True, text=True)
            for line in res.stdout.strip().splitlines():
                print(f"round {r} rate {rate}: {line}", flush=True)
            if res.returncode != 0:
                bad += 1
                os.replace(path, os.path.join(HERE, f"ndjson_batch_fail_{r}.ndjson"))
    print("failing rounds:", bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
