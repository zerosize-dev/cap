#!/usr/bin/env python3
"""Interleaved simd-json tape vs Rattle, one round of each in turn, so that a slow spell of the host
hits both alike. Prints the best and the median round of each, and the median of the per-round ratios. Usage: interleave.py RATTLE_BINARY [ROUNDS] [--core N]"""
import json, os, statistics, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "simdjson-baseline/target/release/simdjson-baseline")
DATA = [("twitter.json", "data/twitter.json", False, 200), ("canada.json", "data/canada.json", False, 60),
        ("citm_catalog.json", "data/citm_catalog.json", False, 80), ("logs.ndjson", "data/logs.ndjson", True, 2),
        ("logs.ndjson, schema", "data/logs.ndjson", True, 2)]

def run(cmd, core):
    out = subprocess.run(["taskset", "-c", core] + cmd, capture_output=True, text=True, check=True, cwd=HERE).stdout
    return json.loads(out.strip().splitlines()[-1])["gbps"]

def main():
    rattle = os.path.abspath(sys.argv[1])
    rounds = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 11
    core = sys.argv[sys.argv.index("--core") + 1] if "--core" in sys.argv else "0"
    print("| Dataset | simd-json tape (best / median) | Rattle tape (best / median) | Rattle vs simd-json (best / median) | Paired |")
    print("|---|---:|---:|---:|---:|")
    for name, path, nd, iters in DATA:
        extra = ["--ndjson"] if nd else []
        simd, ours = [], []
        for _ in range(rounds):
            simd.append(run([BASE, "tape", path, "--iters", str(iters)] + extra, core))
            schema = ["--schema"] if name.endswith("schema") else []
            ours.append(run([rattle, "bench", path, str(iters)] + extra + schema, core))
        a, b = statistics.median(simd), statistics.median(ours)
        x, y = max(simd), max(ours)
        # Each round's two runs are back to back: the median of their ratios resists slow and fast spells.
        paired = statistics.median(o / t for o, t in zip(ours, simd))
        print(f"| {name} | {x:.3f} / {a:.3f} GB/s | {y:.3f} / {b:.3f} GB/s | {100 * (y / x - 1):+.1f}% / {100 * (b / a - 1):+.1f}% "
              f"| {100 * (paired - 1):+.1f}% |", flush=True)

if __name__ == "__main__":
    main()
