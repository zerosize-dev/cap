import ctypes, sys
class RS(ctypes.Structure): _fields_=[("ptr",ctypes.c_void_p),("len",ctypes.c_size_t)]
class RR(ctypes.Structure): _fields_=[("status",ctypes.c_int32),("res",ctypes.c_uint32),("bits",ctypes.c_uint64)]
lib=ctypes.CDLL(sys.argv[1]); f=lib.fl; f.restype=RR; f.argtypes=[ctypes.POINTER(RS)]*3+[ctypes.c_int64]
data=open(sys.argv[2],'rb').read(); n=len(data); nw=(n>>3)+2
src=ctypes.create_string_buffer(data,(nw+64)*8); st=(ctypes.c_int64*4096)(); tw=2*n+66; tp=(ctypes.c_int64*tw)()
names=['TS1','TEV','TUTF','TESC']; best=None
for rep in range(30):
    for nm in names: ctypes.c_ulong.in_dll(lib,nm).value=0
    r=f(ctypes.byref(RS(ctypes.addressof(src),nw*8)),ctypes.byref(RS(ctypes.addressof(st),4096*8)),ctypes.byref(RS(ctypes.addressof(tp),tw*8)),n)
    v=[ctypes.c_ulong.in_dll(lib,nm).value for nm in names]
    if best is None or sum(v[:2])<sum(best[:2]): best=v
print(sys.argv[2].split('/')[-1], dict(zip(names,best)))
