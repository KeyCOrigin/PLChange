from tasks import tasks, CACHE, SIZES, prompt
from render import render
import argparse,json
def prepare(tracks):
    CACHE.mkdir(exist_ok=True)
    for k in tracks:
        data=tasks([k])
        with (CACHE/(k+'.tmp')).open('w') as f:
            for t in data:
                img=None
                if k in ('T1','T2'):
                    img=t['id']+'.png'
                    render(t).save(CACHE/img)
                print(json.dumps(dict(id=t['id'],track=k,split=t['split'],image=img,prompt=prompt(t))),file=f)
        (CACHE/(k+'.tmp')).replace(CACHE/(k+'.jsonl'))
        print(k,len(data),flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--tracks',nargs='+',choices=list(SIZES),default=list(SIZES))
    prepare(ap.parse_args().tracks)
