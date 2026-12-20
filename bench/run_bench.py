#!/usr/bin/env python3
"""Runs every parser on every dataset, pinned to one core, and writes bench/results.json and a Markdown table.

Usage: run_bench.py [--core N] [--rounds R] [--rattle PATH] [--proto PATH]

Each (parser, dataset) pair runs R separate processes; each process reports the median of its own
iterations, and we keep the median over processes. Cycles/byte use the TSC rate measured by the
simd-json harness (TSC ticks / wall time), the same for every parser, since the Rattle binary has no rdtsc."""
import json, os, statistics, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = {
    "twitter.json": ("data/twitter.json", False, 300),
    "canada.json": ("data/canada.json", False, 100),
    "citm_catalog.json": ("data/citm_catalog.json", False, 150),
    "logs.ndjson (100 MB)": ("data/logs.ndjson", True, 5),
}

def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

def run(cmd, core):
    out = subprocess.run(["taskset", "-c", str(core)] + cmd, capture_output=True, text=True, cwd=HERE, check=True).stdout
    return json.loads(out.strip().splitlines()[-1])

def main():
    core = int(arg("--core", "0"))
    rounds = int(arg("--rounds", "5"))
    base = os.path.join(HERE, "simdjson-baseline/target/release/simdjson-baseline")
    parsers = {
        "simd-json DOM": lambda f, nd, it: [base, "dom", f, "--iters", str(it)] + (["--ndjson"] if nd else []),
        "simd-json tape": lambda f, nd, it: [base, "tape", f, "--iters", str(it)] + (["--ndjson"] if nd else []),
    }
    rattle = arg("--rattle", None)
    if rattle:
        parsers["Rattle tape"] = lambda f, nd, it: [rattle, "bench", f, str(it)] + (["--ndjson"] if nd else [])
        # The speculative schema path only applies to NDJSON; on other inputs this row is skipped.
        parsers["Rattle tape + schema"] = lambda f, nd, it: [rattle, "bench", f, str(it), "--ndjson", "--schema"] if nd else None
    proto = arg("--proto", None)
    if proto:
        parsers["Rust prototype (same algorithm)"] = lambda f, nd, it: [proto, "bench", f, str(it)] + (["--ndjson"] if nd else [])
    if not os.path.exists(os.path.join(HERE, "data/logs.ndjson")):
        subprocess.run([sys.executable, os.path.join(HERE, "scripts/gen_ndjson.py"), os.path.join(HERE, "data/logs.ndjson")], check=True)
    results, tsc_rates = {}, []
    for dname, (path, nd, iters) in DATA.items():
        for pname, cmd in parsers.items():
            if cmd(path, nd, iters) is None:
                continue
            runs = [run(cmd(path, nd, iters), core) for _ in range(rounds)]
            for r in runs:
                if "tsc_cycles_per_byte" in r:
                    tsc_rates.append(r["tsc_cycles_per_byte"] * r["bytes"] / r["median_s"])
            gbps = statistics.median(r["gbps"] for r in runs)
            results.setdefault(dname, {})[pname] = {"gbps": gbps, "all": [r["gbps"] for r in runs], "bytes": runs[0]["bytes"]}
            print(f"{dname:24} {pname:16} {gbps:7.3f} GB/s  {[round(r['gbps'], 3) for r in runs]}", flush=True)
    tsc_hz = statistics.median(tsc_rates)
    for d in results.values():
        for p in d.values():
            p["cycles_per_byte"] = tsc_hz / (p["gbps"] * 1e9)
    out = {"tsc_hz": tsc_hz, "core": core, "rounds": rounds, "results": results}
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)
    lines = ["| Dataset | Parser | GB/s | TSC cycles/byte | vs simd-json tape | vs simd-json DOM |", "|---|---|---:|---:|---:|---:|"]
    for dname, d in results.items():
        tape = d["simd-json tape"]["gbps"]; dom = d["simd-json DOM"]["gbps"]
        for pname, p in d.items():
            lines.append(f"| {dname} | {pname} | {p['gbps']:.3f} | {p['cycles_per_byte']:.2f} | "
                         f"{(p['gbps'] / tape - 1) * 100:+.1f}% | {(p['gbps'] / dom - 1) * 100:+.1f}% |")
    table = "\n".join(lines)
    open(os.path.join(HERE, "results.md"), "w").write(table + f"\n\nTSC rate: {tsc_hz / 1e9:.3f} GHz\n")
    print(table)

main()
