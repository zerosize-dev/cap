import ctypes, json, struct, sys, random
class RS(ctypes.Structure): _fields_=[("ptr",ctypes.c_void_p),("len",ctypes.c_size_t)]
class RR(ctypes.Structure): _fields_=[("status",ctypes.c_int32),("res",ctypes.c_uint32),("bits",ctypes.c_uint64)]
lib=ctypes.CDLL(sys.argv[1]); f=lib.fl; f.restype=RR; f.argtypes=[ctypes.POINTER(RS)]*3+[ctypes.c_int64]
def run(data):
    n=len(data); nw=(n>>3)+2
    src=ctypes.create_string_buffer(data,(nw+64)*8); st=(ctypes.c_int64*2048)(); tw=2*n+66; tp=(ctypes.c_int64*tw)()
    r=f(ctypes.byref(RS(ctypes.addressof(src),nw*8)),ctypes.byref(RS(ctypes.addressof(st),2048*8)),ctypes.byref(RS(ctypes.addressof(tp),tw*8)),n)
    return r, tp
def nums(tp,end):
    out=[]
    for i in range(0,end,2):
        w=tp[i]&0xFFFFFFFFFFFFFFFF
        if w>>56==7: out.append(struct.unpack('<d',struct.pack('<q',tp[i+1]))[0] if (w>>48)&3 else tp[i+1])
    return out
valid=["0","-0","0.0","-0.0","1","-1","12345678","123456789","1234567890123456789","9223372036854775807","-9223372036854775808",
 "9223372036854775808","-9223372036854775809","12345678901234567890","1.5","-65.613616999999977","0.000001","1e5","1E-5","-1.5e+300",
 "123456789.5","12345678.25","1234567.1234567890123","0.1234567890123456789","1.7976931348623157e308","5e-324","2.2250738585072014e-308",
 "4.9406564584124654e-324","100000000000000000000000","0.30000000000000004","99999999","999999999999999999","1.0000000000000002"]
invalid=["01","-","1.","-.5",".5","1.e5","1e","1e+","--1","+1","0x10","1.2.3","00","-01","1ee5","1.5e","Infinity","NaN","- 1"]
bad=0
for v in valid:
    for wrap in ("[%s]","[ %s , 1]","{\"k\":%s}","[\"pad\",%s]"):
        doc=(wrap%v).encode(); r,tp=run(doc); ref=[x for x in (lambda o: o if isinstance(o,list) else list(o.values()))(json.loads(doc)) if not isinstance(x,str)]
        got=nums(tp,r.bits) if r.status==0 and r.bits<(1<<62) else None
        refn=[float(x) if isinstance(x,int) and not (-2**63<=x<2**63) else x for x in ref]
        refn=[-0.0 if v in ('-0',) and x==0 else x for x in refn]
        same = got is not None and len(got)==len(refn) and all((type(a)==type(b) or isinstance(b,float)) and (a==b and (str(a)==str(b) or isinstance(a,int))) for a,b in zip(got,refn))
        if not same: bad+=1; print("VALID MISMATCH",doc,got,refn)
for v in invalid:
    doc=("[%s]"%v).encode(); r,tp=run(doc)
    if not (r.status!=0 or r.bits>=(1<<62)): bad+=1; print("ACCEPTED INVALID",doc,nums(tp,r.bits))
random.seed(1)
for _ in range(20000):
    k=random.randint(0,4)
    if k==0: x=random.randint(-10**19,10**19); s=str(x)
    elif k==1: s=repr(random.uniform(-1e3,1e3))
    elif k==2: s=repr(random.random()*10**random.randint(-30,30))
    elif k==3: s="%d.%0*d"%(random.randint(0,10**random.randint(0,9)),random.randint(1,18),random.randint(0,10**8))
    else: s=repr(struct.unpack('<d',struct.pack('<Q',random.getrandbits(63)))[0])
    if 'inf' in s or 'nan' in s: continue
    doc=("[%s]"%s).encode(); r,tp=run(doc); ref=json.loads(doc)[0]
    if isinstance(ref,int) and not (-2**63<=ref<2**63): ref=float(ref)
    got=nums(tp,r.bits)
    if r.status!=0 or r.bits>=(1<<62) or len(got)!=1 or got[0]!=ref or type(got[0])!=type(ref): bad+=1; print("RAND MISMATCH",s,got,ref) if bad<15 else None
print("edge failures:",bad)
