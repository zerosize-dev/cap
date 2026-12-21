#!/usr/bin/env python3
"""Numbers that end exactly at the end of the input, parsed with digits in the padding after it.

The number parser reads eight bytes a step and may read digits past the end of the input; it must
count only those before the end. `json_cli check FILE --dump --pad-digits` pads with '7' instead of
spaces. Each case is compared with Python's json module, as in run_suite.py.

Usage: pad_digits.py PARSER [SEED]"""
import os, random, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def cases(r):
    def digits(n):
        return "".join(r.choice("0123456789") for _ in range(n))
    for length in range(1, 26):
        for sign in ("", "-"):
            whole = str(r.randint(1, 9)) + digits(length - 1)
            yield sign + whole
            for frac in (1, 2, 7, 8, 9, 15, 16, 17, 20, 25):
                yield sign + whole + "." + digits(frac)
                yield sign + "0." + digits(frac)
                yield "[1," + sign + whole + "." + digits(frac) + "]"
    yield from ["0", "-0", "1", "12345678", "123456789", "0.12345678", "1.5e3", "18446744073709551615",
                "18446744073709551616", "9223372036854775808", "-9223372036854775808"]


def main():
    parser = sys.argv[1]
    r = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 9)
    bad = total = 0
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "case.json")
        for text in cases(r):
            total += 1
            with open(path, "w") as f:
                f.write(text)
            ours = subprocess.run([parser, "check", path, "--dump", "--pad-digits"], capture_output=True)
            ref = subprocess.run([sys.executable, "-I", os.path.join(HERE, "canonical.py"), path], capture_output=True)
            if ours.returncode != ref.returncode or (ours.returncode == 0 and ours.stdout != ref.stdout):
                bad += 1
                print("DIFF", text)
    print(f"{total} cases, {bad} disagreements")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
