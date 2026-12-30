import argparse,json,collections
from pathlib import Path

def read(p):
    rows=list(map(json.loads,p.read_text().splitlines()))
    d={r['id']:r for r in rows}
    if len(d)!=len(rows):raise ValueError('Duplicate IDs')
    return d

def score(g,p):
    if g.keys()!=p.keys():raise ValueError('Missing or unexpected IDs')
    groups=collections.Counter()
    matrix=collections.Counter()
    for i,r in g.items():
        a,b=r['label'],p[i]['label']
        matrix[a+' -> '+b]+=1
        if a=='rejected':continue
        groups['tp' if a==b=='risk' else 'fn' if a=='risk' else 'fp' if b=='risk' else 'tn' if b=='preserved' else 'other_error']+=1
    tp,fn,fp,tn=[groups[k] for k in ('tp','fn','fp','tn')]
    accepted=sum(groups.values())
    ratio=lambda n,d:n/d if d else None
    return dict(n=len(g),accuracy=ratio(sum(g[i]['label']==p[i]['label'] for i in g),len(g)),
        accepted_n=accepted,accepted_accuracy=ratio(tp+tn,accepted),risk_precision=ratio(tp,tp+fp),
        risk_recall=ratio(tp,tp+fn),risk_f1=ratio(2*tp,2*tp+fp+fn),confusion=dict(matrix),
        invalid=sum(p[i]['label']=='invalid' for i in g))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=Path('results'))
    out=ap.parse_args().out
    g=read(Path('data/gold.jsonl'))
    p=read(out/'predictions.jsonl')
    result=score(g,p)
    for key in sorted({r['origin'] for r in g.values()}):
        subset={i:v for i,v in g.items() if v['origin']==key}
        result[key]=score(subset,{i:p[i] for i in subset})
    text=json.dumps(result,indent=2)
    (out/'metrics.json').write_text(text)
    (out/'errors.jsonl').write_text(''.join(json.dumps(dict(**p[i],gold=g[i]['label'],origin=g[i]['origin']))+'\n' for i in g if p[i]['label']!=g[i]['label']))
    print(text)
