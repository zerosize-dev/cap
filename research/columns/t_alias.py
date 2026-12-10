import ctypes as C, struct
class RS(C.Structure): _fields_=[("p",C.c_void_p),("n",C.c_size_t)]
class RR(C.Structure): _fields_=[("st",C.c_int32),("r",C.c_uint32),("bits",C.c_uint64)]
L=C.CDLL("out/libalias.so"); f=L.a_pipe; f.restype=RR; f.argtypes=[C.POINTER(RS)]*3+[C.c_int64]
buf=(C.c_uint64*16)(*([0]*16)); out=(C.c_uint64*16)()
b1=RS(C.cast(buf,C.c_void_p),128); b2=RS(C.cast(buf,C.c_void_p),128); o=RS(C.cast(out,C.c_void_p),128)
r=f(C.byref(b1),C.byref(b2),C.byref(o),8); print("same ptr status",r.st,"out[0] bits",out[0])
b3=RS(C.cast(buf,C.c_void_p),128); r=f(C.byref(b1),C.byref(b3),C.byref(b1),8); print("out==in too, status",r.st)
# distinct pointers into the SAME allocation, non-overlapping ranges: ok?
big=(C.c_uint64*64)()
r1=RS(C.cast(big,C.c_void_p),256); 
addr=C.addressof(big)
r2=RS(addr+256,128); r3=RS(addr+384,128)
r=f(C.byref(r1),C.byref(r2),C.byref(r3),8); print("disjoint ranges status",r.st)
# off-by-8 overlap
r2=RS(addr+8,128); r=f(C.byref(r1),C.byref(r2),C.byref(r3),8); print("overlap by shifted view status",r.st)
