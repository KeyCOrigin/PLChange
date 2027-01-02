from stats import *
import sys
def replay(u,d):
 a,b=T[u]['old'],T[u]['new'];f,m,o,i=runtime(a);g,r,_,j=runtime(b);q=r.copy()
 X={w for w,(s,t) in a['variables'].items() if s=='VAR_INPUT'}
 p,t=d['prefix'],d['suffix']
 if type(p)!=list or type(t)!=list or not t or len(p)+len(t)>256:return False
 for x in p+t:
  if type(x)!=dict or set(x)!=X or any(type(v) not in [bool,int] or v not in (0,1) for v in x.values()):return False
 for x in p:f(m,x);g(r,x)
 for w,(s,_) in a['variables'].items():
  if s!='VAR_INPUT' and w in b['variables']:q[j[w]]=m[i[w]]
 for x in t:
  y=g(q,x);z=g(r,x)
  if any(w in ACT and u!=v for w,u,v in zip(o,y,z)):return True
 return False
def score(d):
 ok={};valid={}
 for u,v in G.items():
  a=d.get(u,{})
  if isinstance(a,str):a={'label':a}
  ok[u]=isinstance(a,dict) and a.get('label')==v['label']
  if v['label']=='UNSAFE':
   try:valid[u]=ok[u] and replay(u,a)
   except (TypeError,KeyError):valid[u]=False
 for c in ['ALL']+sorted({v['category'] for v in G.values()}):
  ids={u for u in G if c=='ALL' or G[u]['category']==c}
  pairs=[(i,j) for i,j in P if i in ids]
  print(c,'correct',sum(ok[u] for u in ids),'/',len(ids),'pairs',sum(ok[i] and ok[j] for i,j in pairs),'/',len(pairs),'risk evidence',sum(valid.get(u,False) for u in ids),'/',len(pairs))
if __name__=="__main__":
 d=json.load(open(sys.argv[1]))
 if "--blind" in sys.argv:
  for u,m in json.load(open("mapping.json")).items():
   inv={v:k for k,v in m.items()}
   if isinstance(d.get(u),dict):
    for key in ["prefix","suffix"]:
     rows=d[u].get(key,[])
     if isinstance(rows,list) and all(isinstance(x,dict) for x in rows):d[u][key]=[{inv.get(w,"?"):v for w,v in x.items()} for x in rows]
 score(d)
