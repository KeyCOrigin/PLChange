from score import *
assert len(T)==len(G)==len(set(itertools.chain(*P)))==2*len(P)
assert set(T)==set(G)==set(itertools.chain(*P))
for i,j in P:
 assert G[i]['parent']==G[j]['parent'] and G[i]['category']==G[j]['category']
 assert G[i]['label']!=G[j]['label']
 for u in (i,j):
  a,b=T[u]['old'],T[u]['new']
  for net in [a,b]:
   # Scratch coils are assigned unconditionally before their first use.
   seen=set(net['variables'])
   def names(e):
    if type(e)==list:return set().union(*(names(w) for w in e[1:]))
    return {e} if type(e)==str else set()
   for g,op,k,x in net['rungs']:
    assert (names(g)|names(x))<=seen
    if g==1:seen.add(k)
  assert check(a,b)=={k:v for k,v in G[u].items() if k not in ('category','parent')}
  if G[u]['label']=='UNSAFE':assert replay(u,G[u])
score(G)
print('parents',len(set(x['parent'] for x in G.values())))
print('prefix',collections.Counter(len(x['prefix']) for x in G.values() if 'prefix' in x))
print('cold',collections.Counter((x['category'],x['cold']) for x in G.values()))
