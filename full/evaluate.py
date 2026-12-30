import argparse, hashlib, json, os, time
from pathlib import Path
from tasks import CACHE, SIZES, tasks
from PIL import Image

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--model',type=Path,required=True)
    ap.add_argument('--out',type=Path,default=Path('results'))
    ap.add_argument('--tracks',nargs='+',choices=list(SIZES),default=list(SIZES))
    ap.add_argument('--check',action='store_true',help='Check prepared inputs without loading a model')
    a=ap.parse_args()
    if not a.check and not a.model.is_dir():ap.error('Provide a local model directory')
    records=[]; hashes={}
    for track in dict.fromkeys(a.tracks):
        path=CACHE/(track+'.jsonl')
        data=list(map(json.loads,path.read_text().splitlines()))
        if [r['id'] for r in data]!=[r['id'] for r in tasks([track])]:raise ValueError(track)
        hashes[track]=digest(path)
        for r in data:
            if r['image']:
                hashes[r['id']]=digest(CACHE/r['image'])
                with Image.open(CACHE/r['image']) as im:im.verify()
            if not r['prompt']:raise ValueError(r['id'])
        records.extend(data)
        print(track,len(data),'max chars',max(len(r['prompt']) for r in data))
    if a.check:return
    os.environ['HF_HUB_OFFLINE']='1'
    import torch,transformers
    from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    cfg=dict(model=str(a.model.resolve()),transformers=transformers.__version__,torch=str(torch.__version__),
             dtype=str(dtype),gpu=torch.cuda.get_device_name(0),inputs=hashes,tracks=a.tracks,
             script=digest(Path(__file__)),do_sample=False,max_new_tokens={'T3':512,'other':8})
    a.out.mkdir(parents=True,exist_ok=True)
    meta=a.out/'config.json';path=a.out/'predictions.jsonl'
    if (meta.exists() and json.loads(meta.read_text())!=cfg) or (path.exists() and not meta.exists()):
        raise ValueError('Configuration changed, choose a new --out')
    meta.write_text(json.dumps(cfg,indent=2))
    done={json.loads(s)['id'] for s in path.read_text().splitlines()} if path.exists() else set()
    if all(t['id'] in done for t in records):return
    proc=AutoProcessor.from_pretrained(a.model,local_files_only=True)
    model=Qwen3VLForConditionalGeneration.from_pretrained(a.model,dtype=dtype,device_map='auto',local_files_only=True,attn_implementation='sdpa').eval()
    with path.open('a',encoding='utf8') as f,torch.inference_mode():
        for i,r in enumerate(records,1):
            if r['id'] in done:continue
            content=[];kwargs={}
            if r['image']:
                with Image.open(CACHE/r['image']) as im:kwargs['images']=[im.convert('RGB')]
                content.append({'type':'image'})
            content.append({'type':'text','text':r['prompt']})
            txt=proc.apply_chat_template([dict(role='user',content=content)],tokenize=False,add_generation_prompt=True)
            inputs=proc(text=[txt],return_tensors='pt',**kwargs).to(model.device)
            n=inputs.input_ids.shape[1]
            torch.cuda.synchronize();start=time.perf_counter()
            ids=model.generate(**inputs,do_sample=False,max_new_tokens=512 if r['track']=='T3' else 8,use_cache=True)
            torch.cuda.synchronize();seconds=time.perf_counter()-start
            raw=proc.batch_decode(ids[:,n:],skip_special_tokens=True)[0].strip()
            row=dict(id=r['id'],track=r['track'],raw=raw,input_tokens=n,generated_tokens=ids.shape[1]-n,seconds=seconds)
            print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
            print(i,len(records),r['track'],r['id'],raw[:50],flush=True)
if __name__=='__main__':main()
