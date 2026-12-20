#!/usr/bin/env python3
"""JSONTestSuite runner. Usage: run_suite.py PARSER_BINARY [--values] [--extra FILE...]

PARSER_BINARY is invoked as `PARSER check FILE [--dump]` and must exit 0 to accept, 1 to reject
(any other status, e.g. a crash, is a failure for every category).
  y_*  must be accepted (and, with --values, dump exactly what tests/canonical.py dumps)
  n_*  must be rejected
  i_*  implementation-defined: either answer passes; the choice is reported
--extra files must be accepted and match canonical.py's dump (used for the benchmark corpora)."""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SUITE = os.path.join(HERE, "..", "third_party", "JSONTestSuite", "test_parsing")

def run(parser, path, dump):
    cmd = [parser, "check", path] + (["--dump"] if dump else [])
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return "timeout", b""
    return p.returncode, p.stdout

def canonical(path):
    p = subprocess.run([sys.executable, "-I", os.path.join(HERE, "canonical.py"), path], capture_output=True)
    return p.stdout if p.returncode == 0 else None

def main():
    parser = sys.argv[1]
    values = "--values" in sys.argv
    extra = sys.argv[sys.argv.index("--extra") + 1:] if "--extra" in sys.argv else []
    fails, counts, impl = [], {"y": [0, 0], "n": [0, 0], "i": [0, 0]}, {"accepted": [], "rejected": []}
    vchecked = 0
    for name in sorted(os.listdir(SUITE)):
        kind = name[0]
        path = os.path.join(SUITE, name)
        code, out = run(parser, path, values and kind == "y")
        counts[kind][1] += 1
        if code not in (0, 1):
            fails.append(f"{name}: crashed or timed out ({code})")
            continue
        if kind == "y":
            if code != 0:
                fails.append(f"{name}: rejected valid JSON"); continue
            if values:
                ref = canonical(path)
                if ref is not None:
                    vchecked += 1
                    if out != ref:
                        fails.append(f"{name}: value mismatch\n   got {out[:200]!r}\n  want {ref[:200]!r}"); continue
        elif kind == "n" and code != 1:
            fails.append(f"{name}: accepted invalid JSON"); continue
        elif kind == "i":
            impl["accepted" if code == 0 else "rejected"].append(name)
        counts[kind][0] += 1
    for path in extra:
        code, out = run(parser, path, True)
        ref = canonical(path)
        ok = code == 0 and out == ref
        print(f"extra {os.path.basename(path)}: {'OK (values identical to Python json)' if ok else 'FAIL'}")
        if not ok:
            fails.append(f"{path}: extra corpus mismatch (code {code})")
    total = sum(c[1] for c in counts.values()); passed = sum(c[0] for c in counts.values())
    print(f"y_ (must accept): {counts['y'][0]}/{counts['y'][1]}")
    print(f"n_ (must reject): {counts['n'][0]}/{counts['n'][1]}")
    print(f"i_ (either):      {counts['i'][0]}/{counts['i'][1]}  "
          f"(accepted {len(impl['accepted'])}, rejected {len(impl['rejected'])})")
    if values: print(f"values compared against Python json: {vchecked} y_ files")
    print(f"TOTAL {passed}/{total} pass")
    for f in fails: print("FAIL", f)
    if "-v" in sys.argv:
        print("i_ accepted:", " ".join(impl["accepted"]))
    sys.exit(1 if fails else 0)

main()
