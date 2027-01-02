"""Restricted ST to sequential rung networks. No source code is evaluated."""
import ast,re,json,collections
def expr(s):
 s=s.replace("INT_TO_DINT ( ","INT_TO_DINT(").replace(" )",")")
 s=re.sub(r'\bINT_TO_DINT\((\w+)\)',r'\1',s)
 s=re.sub('(?<![<>])=', '==',s.replace('<>','!=')).replace('!==','!=')
 s=re.sub(r'\b(AND|OR|NOT)\b',lambda m:m[0].lower(),s)
 def tree(a):
  if isinstance(a,ast.Name):return {'TRUE':1,'FALSE':0}.get(a.id,a.id)
  if isinstance(a,ast.Constant) and type(a.value)==int:return a.value
  if isinstance(a,ast.BoolOp):return ['series' if isinstance(a.op,ast.And) else 'parallel',*map(tree,a.values)]
  if isinstance(a,ast.UnaryOp):return ['NC' if isinstance(a.op,ast.Not) else 'NEG',tree(a.operand)]
  if isinstance(a,ast.BinOp):return [{ast.Add:'ADD',ast.Sub:'SUB'}[type(a.op)],tree(a.left),tree(a.right)]
  if isinstance(a,ast.Compare) and len(a.ops)==1:return [type(a.ops[0]).__name__,tree(a.left),tree(a.comparators[0])]
  raise ValueError(s)
 return tree(ast.parse(s.strip(),mode='eval').body)
def lower(code):
 vs={};r=[];tmp=0;size=0
 for section,body in re.findall(r'\b(VAR_INPUT|VAR_OUTPUT|VAR)\s+(.*?)END_VAR',code,re.S):
  for name,typ in re.findall(r'(\w+)\s*:\s*([^;]+);',body):
   if typ.startswith('ARRAY'):
    size=1+int(re.search(r'\.\.(\d+)',typ)[1])
    for j in range(size):vs['queue'+str(j)]=[section,'INT']
   else:vs[name]=[section,typ]
 def freeze(v):
  nonlocal tmp
  tmp+=1;n='_g'+str(tmp);r.append([1,'COIL',n,v]);return n
 def emit(g,n,v):
  if n=='queue[Count]':
   for j in range(size):emit(['series',g,['Eq','Count',j]],'queue'+str(j),v)
  else:r.append([g,'MOVE' if vs[n][1]!='BOOL' else 'GATED_COIL',n,v])
 s=code.split('END_VAR')[-1].split('END_FUNCTION_BLOCK')[0].replace('queue[0]','queue0')
 loop='FOR j := 1 TO Count - 1 DO queue[j-1] := queue[j]; END_FOR;'
 if loop in s:s=s.replace(loop,' '.join(f'IF Count > {j} THEN queue{j-1} := queue{j}; END_IF;' for j in range(1,size)))
 toks=re.findall(r':=|<>|>=|<=|\w+|[^\s]',s);i=0
 def eat(tok):
  nonlocal i
  assert toks[i]==tok,(toks[i],tok);i+=1
 def until(tok):
  nonlocal i
  j=toks.index(tok,i);v=expr(' '.join(toks[i:j]));i=j+1;return v
 def block(g):
  nonlocal i
  while i<len(toks) and toks[i] not in ('END_IF','ELSE','ELSIF','END_CASE') and not toks[i].isdigit():
   if toks[i]=='IF':
    rem=g
    while toks[i] in ('IF','ELSIF'):
     i+=1;cond=freeze(['series',rem,until('THEN')]);block(cond);rem=['series',rem,['NC',cond]]
    if toks[i]=='ELSE':i+=1;block(freeze(rem))
    eat('END_IF');eat(';')
   elif toks[i]=='CASE':
    i+=1;v=until('OF');branches=[]
    # Hold the selector stable across sequenced case networks.
    selector='_s'+str(len(r));r.append([1,'MOVE',selector,v])
    while toks[i].isdigit():
     val=int(toks[i]);i+=1;eat(':');branches.append(val)
     block(freeze(['series',g,['Eq',selector,val]]))
    if toks[i]=='ELSE':i+=1;block(freeze(['series',g,*[['NotEq',selector,z] for z in branches]]))
    eat('END_CASE');eat(';')
   else:
    j=toks.index(':=',i);n=''.join(toks[i:j]);i=j+1;emit(g,n,until(';'))
 block(1);assert i==len(toks)
 return dict(variables=vs,rungs=r)
def runtime(net):
 vs=net['variables'];outputs=[n for n,(s,t) in vs.items() if s=='VAR_OUTPUT']
 names=list(vs)+sorted({n for _,_,n,_ in net['rungs'] if n not in vs})
 idx={n:i for i,n in enumerate(names)}
 def py(a):
  if type(a)==int:return str(a)
  if type(a)==str:return 'm[%d]'%idx[a]
  k,*z=a
  if k in ('NC','NEG'):return '('+('not ' if k=='NC' else '-')+py(z[0])+')'
  op=dict(series=' and ',parallel=' or ',Eq='==',NotEq='!=',Gt='>',GtE='>=',Lt='<',LtE='<=',ADD='+',SUB='-')[k]
  return '('+op.join(map(py,z))+')'
 src=['def scan(m,x):']
 for n,(section,t) in vs.items():
  if section=='VAR_INPUT':src.append(f' m[{idx[n]}]=x[{n!r}]')
 for g,k,n,v in net['rungs']:
  src.append(' if '+py(g)+': '+py(n)+'='+py(v))
 src.append(' return ['+','.join(map(py,outputs))+']')
 scope={};exec('\n'.join(src),{'__builtins__':{}},scope)
 return scope['scan'],[0]*len(names),outputs,idx
