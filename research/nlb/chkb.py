import sys,subprocess,re
f=sys.argv[1]
out=subprocess.run(['./rbpar','out/libtiny.so','cap_parse_par',f,'0.01','0'],capture_output=True,text=True,env={'BND':'1'}).stdout
m=re.search(r'bnd (\d+) (\d+) (\d+) snapbad=(\d+)',out); b=[int(m.group(i)) for i in (1,2,3)]
d=open(f,'rb').read(); L=len(d)
def firstcomma(p):
    ins=False;i=p
    while i<L:
        c=d[i]
        if ins:
            if c==92: i+=2; continue
            if c==34: ins=False
        else:
            if c==34: ins=True
            elif c==44: return i
        i+=1
    return -1
print(f[-9:], [(p, d[p-1:p], firstcomma(p)-p) for p in b if p<L], 'snapbad',m.group(4))
