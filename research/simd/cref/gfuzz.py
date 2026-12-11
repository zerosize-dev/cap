import ctypes, sys, random, json, math
class RS(ctypes.Structure): _fields_=[("ptr",ctypes.c_void_p),("len",ctypes.c_size_t)]
class RR(ctypes.Structure): _fields_=[("status",ctypes.c_int32),("res",ctypes.c_uint32),("bits",ctypes.c_uint64)]
lib=ctypes.CDLL(sys.argv[1]); f=lib.fl; f.restype=RR; f.argtypes=[ctypes.POINTER(RS)]*3+[ctypes.c_int64]
def ok(data):
    n=len(data); nw=(n>>3)+2
    src=ctypes.create_string_buffer(data,(nw+64)*8); st=(ctypes.c_int64*4096)(); tw=2*n+66; tp=(ctypes.c_int64*tw)()
    r=f(ctypes.byref(RS(ctypes.addressof(src),nw*8)),ctypes.byref(RS(ctypes.addressof(st),4096*8)),ctypes.byref(RS(ctypes.addressof(tp),tw*8)),n)
    return r.status==0 and r.bits<(1<<62)
def bad_const(x): raise ValueError(x)
def has_lone_surrogate(o):
    if isinstance(o,str):
        try: o.encode('utf-8'); return False
        except UnicodeEncodeError: return True
    if isinstance(o,list): return any(has_lone_surrogate(x) for x in o)
    if isinstance(o,dict): return any(has_lone_surrogate(k) or has_lone_surrogate(v) for k,v in o.items())
    return False
def ref(b):
    try: s=b.decode('utf-8')
    except UnicodeDecodeError: return False
    def pf(x):
        v=float(x)
        if math.isinf(v): raise ValueError(x)
        return v
    try: o=json.loads(s,object_pairs_hook=lambda kv: [x for p in kv for x in p],parse_constant=bad_const,parse_float=pf,parse_int=lambda x: pf(x) if len(x)>300 else int(x))
    except Exception: return False
    if has_lone_surrogate(o): return False
    return True
random.seed(int(sys.argv[2]) if len(sys.argv)>2 else 1)
def gen(d=0):
    k=random.randint(0,9 if d<4 else 5)
    if k==0: return random.choice(['true','false','null'])
    if k==1: return str(random.randint(-10**6,10**6))
    if k==2: return repr(random.uniform(-1e5,1e5))
    if k in(3,4,5): return json.dumps(''.join(random.choice('ab \\"\u00e9\u4e2d/\n\t\U0001F600') for _ in range(random.randint(0,8))),ensure_ascii=random.random()<0.5)
    ws=lambda: random.choice(['',' ','\n  ','\t'])
    if k in(6,7): return '['+ws()+(','+ws()).join(gen(d+1) for _ in range(random.randint(0,4)))+ws()+']'
    return '{'+ws()+(','+ws()).join(json.dumps(random.choice(['a','b','k\u00e9','']))+ws()+':'+ws()+gen(d+1) for _ in range(random.randint(0,4)))+ws()+'}'
toks=[b'{',b'}',b'[',b']',b':',b',',b'"',b'\\',b' ',b'1',b'-',b'.',b'e',b't',b'\x00',b'\x1f',b'\xc3',b'\xa9',b'\\u',b'D800',b'n',b'"a"']
bad=0; N=int(sys.argv[3]) if len(sys.argv)>3 else 20000; acc=0
for it in range(N):
    doc=gen().encode()
    if random.random()<0.3: doc=b' '*random.randint(0,70)+doc
    m=random.randint(0,3)
    for _ in range(m):
        if not doc: break
        p=random.randint(0,len(doc)); op=random.randint(0,2)
        if op==0: doc=doc[:p]+random.choice(toks)+doc[p:]
        elif op==1: doc=doc[:p]+doc[p+1:]
        else: doc=doc[:p]+random.choice(toks)+doc[p+1:]
    e=ref(doc); g=ok(doc); acc+=e
    if e!=g:
        bad+=1
        if bad<=12: print('MISMATCH expect',e,'got',g,repr(doc[:200]))
print('fuzz mismatches',bad,'of',N,'valid',acc)
