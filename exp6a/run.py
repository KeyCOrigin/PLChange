import argparse, hashlib, json, os, time
from pathlib import Path
from PIL import Image

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--model',required=True,type=Path)
    ap.add_argument('--out',type=Path,default=Path('results'))
    args=ap.parse_args()
    if not args.model.is_dir():
        ap.error('--model must point to a local Qwen3-VL-8B-Instruct directory')
    os.environ['HF_HUB_OFFLINE']='1'
    import torch, transformers
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA is required for this baseline')
    prompt=Path('prompt.txt').read_text().strip()
    files=sorted(Path('images').glob('*.png'))
    if len(files)!=80:
        raise RuntimeError('Run python prepare.py first in a clean exp6a directory')
    args.out.mkdir(exist_ok=True,parents=True)
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    cfg=dict(model=str(args.model.resolve()),transformers=transformers.__version__,torch=str(torch.__version__),
             dtype=str(dtype),gpu=torch.cuda.get_device_name(0),prompt=prompt,max_new_tokens=8,
             images={p.stem:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    meta=args.out/'config.json'
    if meta.exists() and json.loads(meta.read_text())!=cfg:
        raise RuntimeError('Settings changed. Use a new --out directory.')
    meta.write_text(json.dumps(cfg,indent=2))
    output=args.out/'predictions.jsonl'
    done={json.loads(x)['id'] for x in output.read_text().splitlines()} if output.exists() else set()
    if done==set(cfg['images']):
        print('All predictions exist')
        return
    proc=AutoProcessor.from_pretrained(args.model,local_files_only=True)
    model=Qwen3VLForConditionalGeneration.from_pretrained(args.model,local_files_only=True,
        dtype=dtype,device_map='auto',attn_implementation='sdpa').eval()
    msg=[dict(role='user',content=[dict(type='image'),dict(type='text',text=prompt)])]
    text=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
    with output.open('a',encoding='utf8') as f,torch.inference_mode():
        for i,p in enumerate(files,1):
            if p.stem in done:continue
            with Image.open(p) as im:
                inputs=proc(text=[text],images=[im.convert('RGB')],return_tensors='pt').to(model.device)
            n=inputs.input_ids.shape[1]
            torch.cuda.synchronize()
            start=time.perf_counter()
            ids=model.generate(**inputs,do_sample=False,max_new_tokens=8,use_cache=True)
            torch.cuda.synchronize()
            dt=time.perf_counter()-start
            raw=proc.batch_decode(ids[:,n:],skip_special_tokens=True)[0].strip()
            label={'A':'risk','B':'preserved','C':'rejected'}.get(raw,'invalid')
            row=dict(id=p.stem,label=label,raw=raw,seconds=dt,input_tokens=n,generated_tokens=ids.shape[1]-n)
            print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
            print(i,'/80',p.stem,label,round(dt,3),flush=True)
if __name__=='__main__':main()
