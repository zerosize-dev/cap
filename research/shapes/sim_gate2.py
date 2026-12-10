import sys,itertools,io,contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from stats8 import lays
def sup(l): return l!=('E',) and l[1]>0 and l[0]<=4 and l[0]+l[1]<=18 and l[2]<=2
BASE=112; HIT=80; FAILA=24; UPD=12; PARKC=4
def run(dec,nc,inc,d1,dm,th,hold,cap,init=None):
    lst=[None]*nc; score=init if init is not None else cap//2; hold_c=0; parked=False
    cost=0
    for x in dec:
        s=sup(x)
        if parked:
            if hold_c>0:
                hold_c-=1; cost+=BASE+PARKC; continue
            parked=False
        pos=lst.index(x) if (s and x in lst) else -1
        if pos>=0:
            cost+=HIT+FAILA*pos
            if pos==0: score=min(score+inc,cap)
            else:
                lst.insert(0,lst.pop(pos)); score-=d1
        else:
            cost+=BASE+FAILA*nc+UPD
            if s:
                lst.pop(); lst.insert(0,x)
            score-=dm
        score=max(score,0)
        if score<th:
            parked=True; hold_c=hold; score=th+1
    return cost/len(dec)
import io
datas={}
for f in ['canada','marine_ik','mesh','numbers']:
    with contextlib.redirect_stdout(io.StringIO()):
        L=lays(f'/home/user/cap/bench/data/{f}.json')
    datas[f]=[x for x in L if x!=('E',) and x[1]>0]
def ev(**kw):
    return {f:run(d,**kw) for f,d in datas.items()}
print('base',BASE)
for nc in (1,2,3):
    print('nogate nc',nc,{k:round(v) for k,v in ev(nc=nc,inc=0,d1=0,dm=0,th=-1,hold=0,cap=7).items()})
best=[]
for nc in (2,3):
  for inc,d1,dm in [(2,1,3),(2,1,4),(1,1,2),(3,1,4),(3,2,5),(2,2,4)]:
    for th in (2,3,4):
      for hold in (32,128):
        for cap in (15,):
          r=ev(nc=nc,inc=inc,d1=d1,dm=dm,th=th,hold=hold,cap=cap)
          tot=sum(r.values())
          best.append((tot,nc,inc,d1,dm,th,hold,cap,{k:round(v) for k,v in r.items()}))
best.sort(key=lambda x:x[0])
for b in best[:8]: print(b)
