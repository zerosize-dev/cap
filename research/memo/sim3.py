import re
fs="twitter citm_catalog github_events apache_builds update-center gsoc-2018 tree-pretty instruments".split()
for f in fs:
    d=open('../../bench/data/'+f+'.json','rb').read()
    last={};n=len(d)
    cnt=hit=0;hb=0;tb=0;res={}
    pk=None
    for m in re.finditer(rb'"((?:[^"\\]|\\.)*)"(\s*:)?|[{\[]',d):
        if m.group(2): pk=m.group(1); continue
        if m.group()[:1] in b'{[': pk=None; continue
        v=m.group(1); L=len(v)+1
        cnt+=1; tb+=L
        if last.get(pk)==v:
            for cap in (8,16,24,32,48): 
                if L<=cap: res[cap]=res.get(cap,0)+1
            hit+=1;hb+=L
        last[pk]=v
    print(f"{f:20s} strvals={cnt} hit={100*hit/cnt:.0f}% hitbytes/file={100*hb/n:.1f}%  hits<=cap%: "+str({k:round(100*v/cnt) for k,v in sorted(res.items())}))
