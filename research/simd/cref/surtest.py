import ctypes, sys, random
class RS(ctypes.Structure): _fields_=[("ptr",ctypes.c_void_p),("len",ctypes.c_size_t)]
class RR(ctypes.Structure): _fields_=[("status",ctypes.c_int32),("res",ctypes.c_uint32),("bits",ctypes.c_uint64)]
def mk(path):
    lib=ctypes.CDLL(path); f=lib.fl; f.restype=RR; f.argtypes=[ctypes.POINTER(RS)]*3+[ctypes.c_int64]
    def ok(data):
        n=len(data); nw=(n>>3)+2
        src=ctypes.create_string_buffer(data,(nw+64)*8); st=(ctypes.c_int64*4096)(); tw=2*n+66; tp=(ctypes.c_int64*tw)()
        r=f(ctypes.byref(RS(ctypes.addressof(src),nw*8)),ctypes.byref(RS(ctypes.addressof(st),4096*8)),ctypes.byref(RS(ctypes.addressof(tp),tw*8)),n)
        return r.status==0 and r.bits<(1<<62)
    return ok
A=mk(sys.argv[1]); B=mk(sys.argv[2])
pieces=[r'\ud83d\ude00',r'\ud83d',r'\ude00',r'\uD83D\uDE00',r'\u00e9',r'\uDBFF\uDFFF',r'\ud800\u0041',r'\ud800x',r'\u12',r'\u12G4',r'\uabcd',r'\n',r'\"',r'\\',r'\x',r'\ud800\\ude00',r'\udc00\ud800',r'\uD800\uDc00',r'\uDd00']
rnd=random.Random(5); mism=0; tot=0
for pad in range(0,140):
    for p in pieces:
        for q in ['',r'\u0041',r'\ud83d\ude00','\u00e9'.encode().decode('latin1')]:
            s=b'["'+b'a'*pad+(p+q).encode('latin1')+b'"]'
            tot+=1
            if A(s)!=B(s): mism+=1; print('MISMATCH',s[-40:],A(s),B(s)) if mism<5 else None
print('surrogate cases',tot,'mismatches',mism)
