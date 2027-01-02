from check import *
T={x['id']:x for x in map(json.loads,open('public.jsonl'))};G=json.load(open('gold.json'));P=json.load(open('pairs.json'))
def signals(i,j):
 def diff(x,y):
  if x==y:return []
  if type(x)==list:return sum((diff(a,b) for a,b in zip(x,y)),[])
  return [x]
 return diff(T[i]['old']['rungs'],T[j]['old']['rungs'])
if __name__=='__main__':
 for i,j in P:
  if G[i]['label']=='UNSAFE':i,j=j,i
  print(G[i]['category'],*signals(i,j),*signals(j,i),len(G[j]['prefix']),len(G[j]['suffix']))
