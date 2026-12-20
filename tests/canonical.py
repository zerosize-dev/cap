#!/usr/bin/env python3
"""Reference canonical dump of a JSON file, matching the parsers' --dump format.
Strings: hex of UTF-8 bytes. Integers without '.'/'e' that fit i64 (or u64 if non-negative): i<value>.
Everything else numeric: d<16 hex digits of the IEEE-754 double>. Duplicate keys are kept in order."""
import json, struct, sys

class Pairs(list): pass
class Num(str): pass

def num_int(s):
    v = int(s)
    if -(1 << 63) <= v < (1 << 64):
        return Num("i%d" % v)
    return Num("d%016x" % struct.unpack("<Q", struct.pack("<d", float(s)))[0])

def num_float(s):
    return Num("d%016x" % struct.unpack("<Q", struct.pack("<d", float(s)))[0])

def dump(v, out):
    if isinstance(v, Pairs):
        out.append("{")
        for k, (key, val) in enumerate(v):
            if k: out.append(",")
            dump(key, out); out.append(":"); dump(val, out)
        out.append("}")
    elif isinstance(v, list):
        out.append("[")
        for k, x in enumerate(v):
            if k: out.append(",")
            dump(x, out)
        out.append("]")
    elif isinstance(v, Num): out.append(v)
    elif isinstance(v, str):
        out.append('"' + v.encode("utf-8").hex() + '"')
    elif v is True: out.append("t")
    elif v is False: out.append("f")
    elif v is None: out.append("n")
    else: out.append(v)  # already canonical number text


def main():
    data = open(sys.argv[1], "rb").read().decode("utf-8")
    v = json.loads(data, object_pairs_hook=Pairs, parse_int=num_int, parse_float=num_float,
                   parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    out = []
    dump(v, out)
    sys.stdout.write("".join(out) + "\n")

main()
