import re,sys
# Produce a variant file: move func 12 (parse) to id 17 at the end, leave slot 12 for new function text read from argv[2].
src=open(sys.argv[1]).read().split('\n')
out=sys.argv[3]
newf=open(sys.argv[2]).read() if sys.argv[2]!='-' else ''
# locate func 12 block
i12=next(i for i,l in enumerate(src) if l.startswith('node $fn_12 = Func'))
# the comment header begins at the "# ----" line before '# func 12'
start=i12
while not src[start].startswith('# func 12'): start-=1
start-=1  # the dashes line
i13=next(i for i,l in enumerate(src) if l.startswith('node $fn_13 = Func'))
end=i13
while not src[end].startswith('# func 13'): end-=1
end-=1
parse=src[start:end]
rest=src[:start]+['@@NEWF@@']+src[end:]
# find the last 'output' line to append parse before
oi=max(i for i,l in enumerate(rest) if l.startswith('output '))
rest=rest[:oi]+parse+rest[oi:]
t='\n'.join(rest).replace('@@NEWF@@',newf)
t=t.replace('node $fn_12 = Func i64x1 a=12 b=0','node $fn_12 = Func i64x1 a=17 b=0')
t=t.replace('export func cap::parse 12','export func cap::parse 17')
t=t.replace('c_export 0 func=12','c_export 0 func=17')
t=t.replace('proof 18 rule=func_sig target=12 lo=1','proof 18 rule=func_sig target=17 lo=1')
t=re.sub(r'func_region_effect func=12 ','func_region_effect func=17 ',t)
open(out,'w').write(t)
