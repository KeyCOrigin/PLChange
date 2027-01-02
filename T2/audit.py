import json,collections
from sklearn.model_selection import LeaveOneGroupOut,cross_val_predict
from sklearn.ensemble import RandomForestClassifier
for folder in ('.',):
 G=json.load(open(folder+'/gold.json'));P=json.load(open(folder+'/pairs.json'))
 for view in ['public','blind']:
  T={t['id']:t for t in map(json.loads,open(folder+'/'+view+'.jsonl'))}
  X={}
  for i,j in P:
   assert G[i]['cold']==G[j]['cold']
   for u,v in [(i,j),(j,i)]:
    def diff(a,b):
     if a==b:return []
     if isinstance(a,list):return sum((diff(x,y) for x,y in zip(a,b)),[])
     return [a]
    a=T[u]['old'];r=a['rungs'];V=a['variables']
    names=diff(r,T[v]['old']['rungs'])+diff(T[u]['new']['rungs'],T[v]['new']['rungs'])
    k=names[0];s=json.dumps(r)
    X[u]=[len(s),len(k),list(V).index(k),int(V[k][0]=='VAR_INPUT'),s.count(json.dumps(k)),s.find(json.dumps(k)),s.rfind(json.dumps(k))]
  y=[G[u]['label'] for u in X]
  p=cross_val_predict(RandomForestClassifier(random_state=7,n_estimators=120),list(X.values()),y,groups=[G[u]['parent'][4:-3] for u in X],cv=LeaveOneGroupOut())
  ok=dict(zip(X,p==y));print(folder,view,sum(ok.values()),len(X),sum(ok[i] and ok[j] for i,j in P),len(P),flush=True)
