import ctypes, sys, glob, os
class RS(ctypes.Structure): _fields_=[("ptr",ctypes.c_void_p),("len",ctypes.c_size_t)]
class RR(ctypes.Structure): _fields_=[("status",ctypes.c_int32),("res",ctypes.c_uint32),("bits",ctypes.c_uint64)]
lib=ctypes.CDLL(sys.argv[1]); f=lib.fl; f.restype=RR; f.argtypes=[ctypes.POINTER(RS)]*3+[ctypes.c_int64]
def ok(data):
    n=len(data); nw=(n>>3)+2
    src=ctypes.create_string_buffer(data,(nw+64)*8); st=(ctypes.c_int64*4096)(); tw=2*n+66; tp=(ctypes.c_int64*tw)()
    r=f(ctypes.byref(RS(ctypes.addressof(src),nw*8)),ctypes.byref(RS(ctypes.addressof(st),4096*8)),ctypes.byref(RS(ctypes.addressof(tp),tw*8)),n)
    return r.status==0 and r.bits<(1<<62)
D='/home/user/cap/harness/testdata/jsontestsuite/'
cat={}
for p in sorted(glob.glob(D+'*.json')):
    b=os.path.basename(p); d=open(p,'rb').read(); a=ok(d)
    k=b[0]
    if k=='y' and not a: cat.setdefault('y_rejected',[]).append(b)
    if k=='n' and a: cat.setdefault('n_accepted',[]).append(b)
for k,v in cat.items(): print(k,len(v)); [print('  ',x) for x in v]
