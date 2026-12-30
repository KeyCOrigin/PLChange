"""Temporary oracle fixtures for testing the evaluator only. No inference."""
from score_all import *
from tempfile import TemporaryDirectory
with TemporaryDirectory() as d:
    path=Path(d)
    gold={r['id']:r for f in ['labels','T3'] for r in read('gold/'+f)}
    with (path/'predictions.jsonl').open('w') as f:
        for t in tasks(list(SIZES)):
            y=gold[t['id']];k=t['track']
            raw=json.dumps(y['diffs']) if k=='T3' else 'ABCDE'[ANS[k].index(y['label'])]
            print(json.dumps(dict(id=t['id'],raw=raw)),file=f)
    r=evaluate(path,list(SIZES))
    assert all(v['accuracy']==1 for v in r.values())
    assert r['T2/test']['binary_n']==75 and r['T2/test']['positives']==9
    assert metrics('T2',[('risk','invalid')])['FN']==1
    assert parse({'track':'T3','inputs':[[]]},'invalid')=='invalid'
    assert not (path/'errors.jsonl').read_text()
    print('Evaluator self-test passed')
