import re,sys
for n in ['twitter','citm_catalog','canada','numbers','gsoc-2018','mesh','marine_ik']:
    d=open(f'/home/user/cap/bench/data/{n}.json','rb').read()
    # strip strings
    t=re.sub(rb'"(?:[^"\\]|\\.)*"',b'""',d)
    toks=re.findall(rb'-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?',t)
    ints=[x for x in toks if not re.search(rb'[.eE]',x)]
    sh=[x for x in ints if len(x.lstrip(b'-'))<=4]
    fl=[x for x in toks if re.search(rb'[.eE]',x)]
    nb=sum(len(x) for x in toks)
    print(f"{n:13s} bytes={len(d):8d} numtok={len(toks):7d} ints={len(ints):7d} (<=4dig {len(sh):7d}) floats={len(fl):7d} numbytes%={100*nb/len(d):.0f} avgfloatlen={sum(map(len,fl))/max(1,len(fl)):.1f}")
