import ctypes, sys
exec(open('surtest.py').read().split('A=mk')[0])
ok=mk(sys.argv[1])
seqs=[b'\xc3',b'\xc3\xa9',b'\xe2\x82',b'\xe2\x82\xac',b'\xf0\x9f\x98',b'\xf0\x9f\x98\x80',b'\x80',b'\xed\xa0\x80',b'\xc0\xaf',b'\xf4\x90\x80\x80',b'\xe0\x80\x80']
bad=0; tot=0
for pad in range(0,1100):
    for q in seqs:
        for tail in [b'a',b'',b'\xc3\xa9']:
            d=b'["'+b'a'*pad+q+tail+b'"]'
            try: d.decode('utf-8'); exp=True
            except UnicodeDecodeError: exp=False
            tot+=1
            if ok(d)!=exp:
                bad+=1
                if bad<4: print('MISMATCH pad',pad,q,tail,'got',ok(d),'exp',exp)
print('utf8 boundary cases',tot,'mismatches',bad)
