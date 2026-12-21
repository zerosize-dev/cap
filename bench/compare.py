#!/usr/bin/env python3
"""Interleaved comparison of Rattle with simd-json, simdjson and yyjson: each round runs every parser once,
in turn, so that a slow spell of the host hits all alike. Prints each parser's median GB/s and the median
of its per-round ratio to Rattle. On NDJSON a second ratio is to Rattle's batched mode, which runs stage 1
over a window of lines at a time. Usage: compare.py RATTLE_BINARY [ROUNDS] [--core N] [--only DATASET]
Build the C/C++ baselines first with cbaseline/build.sh."""
import json, os, statistics, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIMD = os.path.join(HERE, "simdjson-baseline/target/release/simdjson-baseline")
CBASE = os.path.join(HERE, "cbaseline/cbaseline")
DATA = [("twitter.json", "data/twitter.json", False, 200), ("canada.json", "data/canada.json", False, 60),
        ("citm_catalog.json", "data/citm_catalog.json", False, 80), ("logs.ndjson", "data/logs.ndjson", True, 2)]

def parsers(rattle, nd):
    p = {"Rattle tape": lambda f, it: [rattle, "bench", f, str(it)] + (["--ndjson"] if nd else []),
         "simd-json tape": lambda f, it: [SIMD, "tape", f, "--iters", str(it)] + (["--ndjson"] if nd else [])}
    modes = ["simdjson-dom", "simdjson-ondemand", "yyjson"] + (["simdjson-dom-many"] if nd else ["yyjson-insitu"])
    for m in modes:
        p[m] = lambda f, it, m=m: [CBASE, m, f, "--iters", str(it)] + (["--ndjson"] if nd else [])
    if nd:
        p["Rattle tape, batched"] = lambda f, it: [rattle, "bench", f, str(it), "--ndjson", "--batch"]
        p["Rattle tape + schema"] = lambda f, it: [rattle, "bench", f, str(it), "--ndjson", "--schema"]
    return p

def run(cmd, core):
    out = subprocess.run(["taskset", "-c", core] + cmd, capture_output=True, text=True, check=True, cwd=HERE).stdout
    return json.loads(out.strip().splitlines()[-1])["gbps"]

def main():
    rattle = os.path.abspath(sys.argv[1])
    rounds = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 11
    core = sys.argv[sys.argv.index("--core") + 1] if "--core" in sys.argv else "0"
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    print("| Dataset | Parser | GB/s (median) | GB/s (best) | Rattle vs this parser (paired) | Rattle batched vs this parser (paired) |")
    print("|---|---|---:|---:|---:|---:|")
    for name, path, nd, iters in DATA:
        if only and not name.startswith(only):
            continue
        ps = parsers(rattle, nd)
        res = {k: [] for k in ps}
        for _ in range(rounds):
            for k, cmd in ps.items():
                res[k].append(run(cmd(path, iters), core))
        ours = res["Rattle tape"]
        batched = res.get("Rattle tape, batched")
        for k, v in res.items():
            paired = statistics.median(o / t for o, t in zip(ours, v))
            second = f"{100 * (statistics.median(o / t for o, t in zip(batched, v)) - 1):+.1f}%" if batched else "–"
            print(f"| {name} | {k} | {statistics.median(v):.3f} | {max(v):.3f} | {100 * (paired - 1):+.1f}% | {second} |",
                  flush=True)

if __name__ == "__main__":
    main()
