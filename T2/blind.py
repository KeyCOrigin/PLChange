from stats import *
import random
rng=random.Random(779);B={};maps={}
for i,j in P:
 names=list(dict.fromkeys(list(T[i]['old']['variables'])+list(T[i]['new']['variables'])))
 rng.shuffle(names);tab={w:'V%03d'%k for k,w in enumerate(names)}
 def sub(x):
  if isinstance(x,list):return list(map(sub,x))
  if isinstance(x,dict):return {tab.get(k,k):sub(v) for k,v in x.items()}
  return tab.get(x,x)
 for u in [i,j]:
  B[u]=sub(T[u]);maps[u]=tab
  assert all(tuple(T[u][v]['variables'].values())==tuple(B[u][v]['variables'].values()) for v in ['old','new'])
with open('blind.jsonl','w') as f:
 for u in sorted(B):print(json.dumps(B[u]),file=f)
json.dump(maps,open('mapping.json','w'))
