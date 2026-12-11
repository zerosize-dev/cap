import ctypes, json, struct, sys
class RS(ctypes.Structure): _fields_=[("ptr",ctypes.c_void_p),("len",ctypes.c_size_t)]
class RR(ctypes.Structure): _fields_=[("status",ctypes.c_int32),("res",ctypes.c_uint32),("bits",ctypes.c_uint64)]
lib=ctypes.CDLL(sys.argv[1]); f=lib.fl; f.restype=RR; f.argtypes=[ctypes.POINTER(RS)]*3+[ctypes.c_int64]
for fn in sys.argv[2:]:
    data=open(fn,'rb').read(); n=len(data); nw=(n>>3)+2
    src=ctypes.create_string_buffer(data,(nw+64)*8); st=(ctypes.c_int64*2048)(); tw=2*n+2; tp=(ctypes.c_int64*tw)()
    r=f(ctypes.byref(RS(ctypes.addressof(src),nw*8)),ctypes.byref(RS(ctypes.addressof(st),2048*8)),ctypes.byref(RS(ctypes.addressof(tp),tw*8)),n)
    T=tp; end=r.bits
    def val(i):
        w=T[i]&0xFFFFFFFFFFFFFFFF; tag=w>>56
        if tag==7:
            if (w>>48)&3: return struct.unpack('<d',struct.pack('<q',T[i+1]))[0], i+2
            return T[i+1], i+2
        if tag==6: s0=w&((1<<48)-1); return json.loads(b'"'+data[s0:s0+T[i+1]]+b'"'), i+2
        if tag==8: return bool(w&1), i+2
        if tag==9: return None, i+2
        if tag in (1,3):
            close=w&((1<<48)-1); cnt=T[i+1]; j=i+2; out={} if tag==1 else []
            while j<close:
                if tag==1:
                    k,j=val(j); v,j=val(j); out[k]=v
                else:
                    v,j=val(j); out.append(v)
            got=len(out) if tag==3 else len(out)
            assert cnt==got, (fn,i,cnt,got)
            return out, close+2
        raise Exception((fn,i,hex(w)))
    v,j=val(0)
    ref=json.loads(data)
    print(fn.split('/')[-1], 'tape', end, 'OK' if (v==ref and j==end) else 'DIFF', j)
