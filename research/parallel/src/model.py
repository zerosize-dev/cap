#!/usr/bin/env python3
# Cost model for a W-worker chunked parallel cap, from measured constants (see NOTES.md).
# T = abi + spawn(W) + (par_full1 - serial - spawn1)/W   [copy-in + worker tape first-touch faults]
#     + serial/(W*eff)  [parse]   + copy_out + stitch
files = {  # name: (bytes, serial_cap_us, par_full1_us, simdjson GB/s)
 'twitter': (631515, 832, 1303, 4.864),
 'citm':    (1727204, 1887, 2789, 4.520),
 'canada':  (2251051, 5300, 7199, 1.311),
}
extra = {'mesh': (724000, 724000/0.389e3, None, 1.300), 'marine_ik': (2984000, 2984000/0.397e3, None, 1.328)}
ABI=9; SPAWN={1:49,2:82,3:115,4:150}; EFF=1.07
def est(b,ser,p1,W=4,speed=1.0):
    if p1 is None: p1 = ser + 0.85*b/1e3 + 49   # canada-like first-touch overhead 0.85 ns/B
    ovh=(p1-ser-49)/W
    out=0.04*b/631515*1e3/ (1) if False else 0.06*b/1e3   # ~0.06 ns/B copy-out+patch (tape ~ <= 1.6x input)
    stitch=20+ 0.045*b/1e3
    return ABI+SPAWN[W]+ovh+ser/speed/W*EFF+out+stitch
for n,(b,ser,p1,sj) in {**files,**extra}.items():
    sj_us=b/sj/1e3
    for sp in (1.0,2.0):
        t=est(b,ser,p1,4,sp)
        print(f"{n:10s} per-core x{sp:.0f}: {t:7.0f} us = {b/t/1e3:5.2f} GB/s  | simdjson {sj_us:6.0f} us = {sj:.2f} GB/s | ratio {sj_us/t:4.2f}")
