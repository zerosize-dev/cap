import sys,subprocess,re
so,sym=sys.argv[1],sys.argv[2]
out=subprocess.run(["objdump","-d","--no-show-raw-insn",so],capture_output=True,text=True).stdout.splitlines()
ins=[];p=False
for l in out:
    if re.match(r'[0-9a-f]+ <%s>:'%sym,l): p=True; continue
    if p and re.match(r'[0-9a-f]+ <',l): break
    if p:
        m=re.match(r'\s*([0-9a-f]+):\s+(.*)',l)
        if m: ins.append((int(m.group(1),16),m.group(2)))
# backward jumps
loops=[]
for a,t in ins:
    m=re.match(r'(jmp|j\w+)\s+([0-9a-f]+) ',t)
    if m and int(m.group(2),16)<a: loops.append((int(m.group(2),16),a))
# pick largest loop (by span) -> print
loops=[l for l in loops if l[1]-l[0]<20000 and l[0]>0x100 and 'syscall' not in ' '.join(t for a,t in ins if l[0]<=a<=l[1])]
loops.sort(key=lambda x:-(x[1]-x[0]))
loops=[l for l in loops]
print('loops:',[(hex(a),hex(b),b-a) for a,b in loops])
want=(int(sys.argv[3]) if len(sys.argv)>3 and len(sys.argv[3])<3 else 1000) if len(sys.argv)>3 else 0
lo,hi=(loops[want] if want<100 else [l for l in loops if l[0]==int(sys.argv[3],16)][0])
body=[(a,t) for a,t in ins if lo<=a<=hi]
print("loop %x-%x : %d instrs"%(lo,hi,len(body)))
for a,t in body: print("%x: %s"%(a,t))
