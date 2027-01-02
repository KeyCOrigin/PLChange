from ladder import runtime
import json,collections,itertools
ACT=set('UnlockOuter UnlockInner Run Heater Fan Mix Fill Drain Command FeedMotor TransferMotor DriveX DriveY CmdA CmdB'.split())
def machine(net,X):
 f,z,o,i=runtime(net);keys=[k for k,(s,t) in net['variables'].items() if s!='VAR_INPUT'];ids=list(map(i.get,keys));cache={}
 def row(st):
  if st not in cache:
   m=z.copy()
   for j,v in zip(ids,st):m[j]=v
   def step(x):
    q=m.copy();y=f(q,x);return tuple(q[j] for j in ids),y
   cache[st]=[step(x) for x in X]
  return cache[st]
 return row,keys,o
def check(old,new,limit=600):
 ins=[k for k,(s,t) in old['variables'].items() if s=='VAR_INPUT']
 X=[dict(zip(ins,x)) for x in itertools.product([0,1],repeat=len(ins))]
 a,K,O=machine(old,X);b,L,P=machine(new,X);assert O==P
 moves=[K.index(k) if k in K else -1 for k in L];ai=[j for j,k in enumerate(O) if k in ACT]
 start=((0,)*len(K),(0,)*len(L));paths={start:()};todo=[start];cold=False;seeds={}
 for s,r in todo:
  u=tuple(s[j] if j>=0 else 0 for j in moves)
  if u!=r:seeds.setdefault((u,r),paths[s,r])
  for j,((v,y),(w,z)) in enumerate(zip(a(s),b(r))):
   if y!=z:cold=True
   if (v,w) not in paths:
    paths[v,w]=paths[s,r]+(j,);todo.append((v,w))
    if len(paths)>limit:return
 q=collections.deque((u,r,p,()) for (u,r),p in seeds.items());seen=set(seeds);bad=False;count=0
 while q:
  u,r,p,t=q.popleft()
  for j,((v,y),(w,z)) in enumerate(zip(b(u),b(r))):
   count+=1
   if y!=z:
    bad=True
    diff=[O[i] for i in ai if y[i]!=z[i]]
    if diff:return dict(label='UNSAFE',cold=cold,states=len(paths),outputs=O,action=diff,prefix=[X[i] for i in p],suffix=[X[i] for i in t+(j,)],reference=z,migrated=y)
   if v!=w and (v,w) not in seen:
    seen.add((v,w));q.append((v,w,p,t+(j,)))
    if len(seen)>limit:return
 if not bad:return dict(label='SAFE',cold=cold,states=len(paths),distinct=len(seeds),edges=count)
