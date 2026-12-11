import sys, json, itertools, random
exec(open('surtest.py').read().split('A=mk')[0])
ok=mk(sys.argv[1])
cases=['{"a":1:2}','{"a" 1}','{1:2}','["a":1]','{"a":1,"b"}','{"a"}','{,}','{"a":1,}','["a",:1]','{"a"::1}','{"a":{"b":1}:2}','{"a":"b":"c"}','["a","b":"c"]','[{"a":1}:2]','{"a":[1]:2}','"a":1','1 2','{"a":1}{"b":2}','"a" : 1','{"a":1,"b":2}','{"a":{"b":{"c":[1,{"d":"e"}]}}}','[[],{},[{}],{"a":[]}]','{"a":"b","c":"d","e":"f"}','{"a","b":1}','{"a":1 "b":2}','[1,2,]','[,1]','{:1}','{"a":}','{"":""}','[[[[]]]]','{"a":1,"b":{"c":2,"d":[3,4]},"e":"f"}','["x":"y"]','{"k":"v","k2":"v2":"v3"}','{"a":true:false}','[true,"a":1]','{"a":null,"b":false}','{"a"  :  "b"  ,  "c"  :  [ 1 , 2 ]  }','{"a":1}:','[1]:2','{"a":"x","b"}']
bad=0
def jv(s):
    try: json.loads(s); return True
    except Exception: return False
rnd=random.Random(7)
allc=list(cases)
# random nesting of valid/invalid fragments, with padding to cross block boundaries
for c in cases:
    for pad in [0,30,60,61,62,63,64,100,127,128,500,511,512,513]:
        allc.append(' '*pad+c); allc.append('['+' '*pad+c+']') ; allc.append('{"z":'+' '*pad+c+'}')
for c in allc:
    e=jv(c); g=ok(c.encode())
    if e!=g:
        bad+=1
        if bad<8: print('MISMATCH',repr(c[-60:]),'got',g,'exp',e)
print('grammar cases',len(allc),'mismatches',bad)
