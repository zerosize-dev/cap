#!/usr/bin/env python3
"""Emit the 128-bit truncated powers of five used by Eisel-Lemire (q in [-342, 308])
as a Rul `data seg` hex string: 1302 little-endian u64 words, (high, low) per q.

Same derivation as fast_float's table_generation.py.  Usage:
    python3 tools/pow5_table.py > /tmp/pow5.hex
"""
import struct


def entries():
    for q in range(-342, 0):
        power5 = 5 ** -q
        z = 0
        while (1 << z) < power5:
            z += 1
        if q >= -27:
            b = z + 127
            c = 2 ** b // power5 + 1
        else:
            b = 2 * z + 2 * 64
            c = 2 ** b // power5 + 1
            while c >= (1 << 128):
                c //= 2
        yield c
    for q in range(0, 309):
        power5 = 5 ** q
        while power5 < (1 << 127):
            power5 *= 2
        while power5 >= (1 << 128):
            power5 //= 2
        yield power5


def main():
    out = bytearray()
    for c in entries():
        out += struct.pack("<QQ", c >> 64, c & ((1 << 64) - 1))
    assert len(out) == 1302 * 8
    print(out.hex())


if __name__ == "__main__":
    main()
