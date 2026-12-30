from tasks import read,tasks,SIZES
from pathlib import Path
from collections import Counter,defaultdict
import json,argparse

ANS={'T1':['different','equal'],'T2':['risk','preserved','rejected'],
     'micro':['risk','preserved'],'history':['cold_diff','interface','order_sensitive','rename_pending','model_preserved']}
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'))
def parse(t,raw):
    if t['track']=='T3':
        try:
            a=json.loads(raw)
            if not isinstance(a,list) or len(a)!=len(t['inputs']):return 'invalid'
            for d in a:
                if not isinstance(d,dict):return 'invalid'
                if not all(isinstance(x,list) and len(x)==2 and all(type(v) in (int,bool) for v in x) for x in d.values()):return 'invalid'
            return a
        except ValueError:return 'invalid'
    return dict(zip('ABCDE',ANS[t['track']])).get(raw.strip(),'invalid')

def metrics(k,rows):
    m=dict(n=len(rows),invalid=sum(p=='invalid' for g,p in rows),
           accuracy=sum(canonical(g)==canonical(p) for g,p in rows)/len(rows))
    if k=='T3':return m
    m['confusion']=dict(Counter(g+' -> '+p for g,p in rows))
    if k=='history':return m
    pairs=[(g,p) for g,p in rows if g!='rejected']
    pos=ANS[k][0]
    tp=sum(g==p==pos for g,p in pairs)
    n=sum(g==pos for g,p in pairs);pred=sum(p==pos for g,p in pairs)
    m.update(positive=pos,binary_n=len(pairs),positives=n,TP=tp,FN=n-tp,FP=pred-tp,
             precision=tp/pred if pred else None,recall=tp/n if n else None,
             f1=2*tp/(pred+n) if pred+n else None)
    if k=='T2':
        m['accepted_accuracy']=sum(g==p for g,p in pairs)/len(pairs) if pairs else None
        m['rejected_correct']=sum(g==p=='rejected' for g,p in rows)
    return m

def evaluate(out,tracks):
    data=tasks(tracks)
    pred={}
    for line in (out/'predictions.jsonl').read_text().splitlines():
        r=json.loads(line)
        if r['id'] in pred:raise ValueError('Duplicate prediction')
        pred[r['id']]=r
    if pred.keys()!={t['id'] for t in data}:raise ValueError('Missing or extra IDs')
    gold={r['id']:r for f in ['labels','T3'] for r in read('gold/'+f)}
    groups=defaultdict(list);errors=[]
    for t in data:
        i=t['id'];k=t['track'];y=gold[i];g=y['diffs' if k=='T3' else 'label'];p=parse(t,pred[i]['raw'])
        key=k+'/'+t['split']
        groups[key].append((g,p))
        if k in ['micro','T2']:
            sub=t['block'] if k=='micro' else y['origin']
            groups[key+'/'+sub].append((g,p))
        if canonical(p)!=canonical(g):errors.append(dict(id=i,track=k,split=t['split'],raw=pred[i]['raw'],predicted=p,gold=g))
    result={key:metrics(key.split('/')[0],v) for key,v in groups.items()}
    (out/'metrics.json').write_text(json.dumps(result,indent=2))
    (out/'errors.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in errors))
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=Path('results'))
    args=ap.parse_args()
    tracks=json.loads((args.out/'config.json').read_text())['tracks']
    for key,v in evaluate(args.out,tracks).items():print(key,v)
