import re,sys,collections
tok=re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\],:]|[^\s{}\[\],:"]+|\s+')
def run(fn):
    d=open(fn,'rb').read(); n=len(d)
    stack=[]  # per container: [kind, idx]
    last={}   # scheme A: (depth,idx)->key bytes (with quote, up to and incl colon+)
    succ={}   # scheme B: prevkey(or ('^',parentkey))->key
    lastkeyfor={}
    keys=0;hitA=0;hitB=0;kb=0;hitAb=0;hitBb=0
    strv=0;strhit=0;strb=0;strhitb=0;prevstr={}
    ws=0;wshit=0;wsb=0;wshitb=0;lastws={}
    pos=0;prevtok=None;parentkey=[None]
    cur_prevkey=None
    for m in tok.finditer(d):
        t=m.group();s=m.start()
        if t[:1]==b'{':
            stack.append(['o',0,None]);
        elif t[:1]==b'[':
            stack.append(['a',0,None])
        elif t in(b'}',b']'):
            stack.pop()
        elif t[:1]==b'"':
            top=stack[-1] if stack else None
            # is key? next nonws char is ':'
            e=m.end()
            j=e
            while d[j:j+1] in b' \t\r\n': j+=1
            iskey = d[j:j+1]==b':'
            if iskey:
                # key + trailing up to colon inclusive
                full=d[s:j+1]
                dep=len(stack);idx=top[1]
                keys+=1;kb+=len(full)
                if last.get((dep,idx))==full: hitA+=1;hitAb+=len(full)
                last[(dep,idx)]=full
                pk=top[2] if top[2] is not None else ('^',dep)
                if succ.get(pk)==full: hitB+=1;hitBb+=len(full)
                succ[pk]=full
                top[2]=full;top[1]+=1
            else:
                strv+=1;strb+=len(t)
                k=(len(stack),stack[-1][2] if stack else None)
                if prevstr.get(k)==t: strhit+=1;strhitb+=len(t)
                prevstr[k]=t
        elif t.isspace() or t[:1] in b' \t\r\n':
            pass
    # whitespace after newline
    for mm in re.finditer(rb'\n[ \t]*',d):
        pass
    nl=len(re.findall(rb'\n',d))
    print(f"{fn.split('/')[-1]:28s} size={n:9d} keys={keys:7d} keybytes%={100*kb/n:5.1f} hitA%={100*hitA/max(keys,1):5.1f} hitB%={100*hitB/max(keys,1):5.1f} | strvals={strv} strbytes%={100*strb/n:4.1f} samekeyhit%={100*strhit/max(strv,1):5.1f} | nl={nl}")
for f in sys.argv[1:]: run(f)
