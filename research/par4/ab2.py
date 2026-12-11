#!/usr/bin/env python3
# ab2.py file rounds secs libA libB [libC..] : interleaved (order reversed every round) A/B, per-lib median/mean/min of per-round medians (us) + win count vs first lib
import sys,subprocess,statistics as st
f=sys.argv[1]; R=int(sys.argv[2]); secs=sys.argv[3]; libs=sys.argv[4:]
D='/home/user/cap/bench/data/'
res={l:[] for l in libs}
for r in range(R):
    order=libs if r%2==0 else libs[::-1]
    for l in order:
        o=subprocess.run(['/home/user/cap/research/par4/rbpar',l,'cap_parse_par',D+f+'.json',secs,'0'],capture_output=True,text=True).stdout.split()
        res[l].append(float(o[3]))
base=res[libs[0]]
for l in libs:
    v=res[l]; w=sum(1 for a,b in zip(v,base) if a<b)
    print('%-22s med %6.0f mean %6.0f min %6.0f  wins-vs-first %2d/%d  ratio-of-medians %.3f'%(l,st.median(v),st.mean(v),min(v),w,R,st.median(v)/st.median(base)))
