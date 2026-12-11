import json,sys,glob,os
def cnt(o,c):
  if isinstance(o,dict): c[0]+=2; c[1]+=2; c[0]+=len(o); [cnt(v,c) for v in o.values()]
  elif isinstance(o,list): c[0]+=2; c[1]+=2; [cnt(v,c) for v in o]
  else: c[0]+=1
for p in sorted(glob.glob('/home/user/cap/bench/data/*.json')):
  c=[0,0]; cnt(json.load(open(p,'rb')),c); print('%-34s NEVT %7d NCONT %7d  NCONT/NEVT %.3f'%(os.path.basename(p),c[0],c[1],c[1]/c[0]))
