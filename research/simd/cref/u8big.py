import ctypes, sys, random
class RS(ctypes.Structure): _fields_=[("ptr",ctypes.c_void_p),("len",ctypes.c_size_t)]
class RR(ctypes.Structure): _fields_=[("status",ctypes.c_int32),("res",ctypes.c_uint32),("bits",ctypes.c_uint64)]
lib=ctypes.CDLL(sys.argv[1]); f=lib.fl; f.restype=RR; f.argtypes=[ctypes.POINTER(RS)]*3+[ctypes.c_int64]
def ok(data):
    n=len(data); nw=(n>>3)+2
    src=ctypes.create_string_buffer(data,(nw+64)*8); st=(ctypes.c_int64*4096)(); tw=2*n+66; tp=(ctypes.c_int64*tw)()
    r=f(ctypes.byref(RS(ctypes.addressof(src),nw*8)),ctypes.byref(RS(ctypes.addressof(st),4096*8)),ctypes.byref(RS(ctypes.addressof(tp),tw*8)),n)
    return r.status==0 and r.bits<(1<<62)
random.seed(5); bad=0; tot=0
samples=[b'\xc3\xa9',b'\xe2\x82\xac',b'\xf0\x9f\x98\x80',b'\xc3',b'\xa9',b'\xe2\x82',b'\xed\xa0\x80',b'\xc0\xaf',b'\xf4\x90\x80\x80',b'\xff',b'\xe0\x80\xaf',b'\xf0\x80\x80\x80',b'x',b'\xdf\xbf',b'\xef\xbf\xbf',b'\xf4\x8f\xbf\xbf']
for _ in range(6000):
    pad=random.randint(0,3000)
    body=b''.join(random.choice(samples) for _ in range(random.randint(1,40)))
    fill=(b'\xc3\xa9a\xe2\x82\xac'*400)[:random.randint(0,1500)]
    doc=b'["'+fill+b'a'*pad+body+b'"'+b' '*random.randint(0,900)+b']'
    if random.random()<0.2: doc=b'"'+b'a'*pad+body+b'"'
    try: doc.decode('utf-8'); exp=True
    except UnicodeDecodeError: exp=False
    tot+=1
    if ok(doc)!=exp: bad+=1; print(doc[-40:],exp) if bad<5 else None
print('utf8 mismatches',bad,'of',tot)
