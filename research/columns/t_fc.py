import ctypes as C, struct
class RS(C.Structure): _fields_=[("p",C.c_void_p),("n",C.c_size_t)]
class RR(C.Structure): _fields_=[("st",C.c_int32),("r",C.c_uint32),("bits",C.c_uint64)]
L=C.CDLL("out/libcolfc.so")
vals=[1.0,7.0,2.0,9.0,3.0,8.0,10.0,4.0,6.0,0.5]
a=(C.c_double*16)(*vals); o=(C.c_double*16)()
ra=RS(C.cast(a,C.c_void_p),128); ro=RS(C.cast(o,C.c_void_p),128)
for nm in ("k_fc_sum",):
    f=getattr(L,nm); f.restype=RR; f.argtypes=[C.POINTER(RS),C.POINTER(RS),C.c_int64]
    r=f(C.byref(ra),C.byref(ro),10)
    print(nm,r.st,struct.unpack("d",struct.pack("Q",r.bits))[0],list(o)[:10])
