#!/usr/bin/env python3
# gen_mixed.py INDIR OUTDIR [seed]: turn the L_*.json number-array files of gen_layout_tests.py into structured docs
# (pairs [[a,b],..], objects [{"x":a,"y":b,"n":"s"},..], pretty-printed arrays with odd whitespace) so numbers of every layout land
# in different container contexts and on chunk boundaries of the parallel parser.
import sys, os, glob, random, re
ind, outd = sys.argv[1], sys.argv[2]
rnd = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
os.makedirs(outd, exist_ok=True)
for fn in sorted(glob.glob(ind + '/L_*.json')):
    nums = open(fn).read()[1:-1].split(', ')
    nums = nums[:20000]
    base = os.path.basename(fn)[:-5]
    r = rnd.random()
    k = int(base.split('_')[1]) % 4
    if k == 0:
        txt = '[' + ','.join('[%s,%s]' % (nums[i], nums[i+1]) for i in range(0, len(nums)-1, 2)) + ']'
    elif k == 1:
        txt = '[' + ',\n  '.join('{"x":%s,"y":%s,"n":"p%d"}' % (nums[i], nums[i+1], i) for i in range(0, len(nums)-1, 2)) + ']'
    elif k == 2:
        txt = '{"a":[\n' + ',\n'.join('    [%s, %s, %s]' % (nums[i], nums[i+1], nums[i+2]) for i in range(0, len(nums)-2, 3)) + '\n],"b":{"c":[' + ','.join(nums[:100]) + '],"d":null,"e":true}}'
    else:
        txt = '{"coordinates":[[' + '],['.join(','.join(nums[i:i+rnd.randint(1, 7)]) for i in range(0, len(nums)-8, 5)) + ']]}'
    open('%s/M_%s.json' % (outd, base[2:]), 'w').write(txt)
