import itertools
valid = [0x09,0x0a,0x0d,0x20,0x22,0x2b,0x2c,0x2d,0x2e]+list(range(0x30,0x3a))+[0x3a,0x45,0x5b,0x5d,0x61,0x65,0x66,0x6c,0x6e,0x72,0x73,0x74,0x75,0x7b,0x7d]
S = [0x2c,0x3a,0x5b,0x5d,0x7b,0x7d]
Q = 0x22
neg = [b for b in valid if b not in S and b != Q]
# Form A: (b&m) >= T separates S from neg (quote free)
sols=[]
for m in range(128):
    ps = [b&m for b in S]; ns=[b&m for b in neg]
    lo=min(ps)
    if all(x<lo for x in ns): sols.append(('A',m,lo))
print("formA", sols[:10], len(sols))
solsB=[]
for m in range(128):
    for c in range(128):
        ps=[(b&m)^c for b in S]; ns=[(b&m)^c for b in neg]
        lo=min(ps)
        if all(x<lo for x in ns): solsB.append(('B',m,c,lo)); 
        hi=max(ps)
        if all(x>hi for x in ns): solsB.append(('B-',m,c,hi))
print("formB", solsB[:10], len(solsB))
# subsets: which maximal subsets of S can be separated by form A / B  (for 2-test combos)
def sep(subset, allow_quote=False):
    negs = neg + ([] if allow_quote else [Q])
    res=[]
    for m in range(128):
        ps=[b&m for b in subset]; ns=[b&m for b in negs]
        lo=min(ps)
        if all(x<lo for x in ns): res.append(('A',m,lo))
    return res
for r in range(1,7):
    for sub in itertools.combinations(S,r):
        s=sep(list(sub))
        if s and r>=3: print([hex(x) for x in sub], s[:2])
