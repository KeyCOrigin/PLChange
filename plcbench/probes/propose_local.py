"""Generate constrained test hypotheses from local snapshots, with per-prefix raw scores."""
import argparse
from hashlib import file_digest
import os
from pathlib import Path
from time import monotonic

from ..audit.common import digest, jsonl, read_rows
from ..core.data import ROOT, dump, read, sha, write
from .hypotheses import BASE, FIELDS, SYSTEM, advance, replay
from .local import MODELS, prompt_tokens


def propose(model, torch, ids, codes, device, fields):
    inputs = torch.tensor([ids], device=device)
    beams, steps, cache = [("", 0.)], [], None
    for pos, allowed in enumerate(fields):
        result = model(input_ids=inputs, past_key_values=cache, use_cache=True, logits_to_keep=1)
        cache = result.past_key_values
        tokens = [codes[x] for x in allowed]
        logits = result.logits[:, -1, tokens].float().cpu().tolist()
        prefixes = [p for p, _ in beams]
        steps.append(dict(prefixes=prefixes, logits=logits))
        beams = advance(beams, logits, allowed)
        if pos+1 < len(fields):
            parents = [prefixes.index(p[:-1]) for p, _ in beams]
            cache.reorder_cache(torch.tensor(parents, device=device))
            inputs = torch.tensor([[codes[p[-1]]] for p, _ in beams], device=device)
    return dict(steps=steps, proposals=replay(steps, fields))


def inference(out, name, device, base=BASE, fields=FIELDS, system=SYSTEM):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    source = base / "plan/prompts.jsonl.gz"
    model_id, revision = MODELS[name]
    folder = Path.home()/".cache/huggingface/hub"/("models--"+model_id.replace("/", "--"))/"snapshots"/revision
    old = read(ROOT / "evidence/95-collab" / name / "run.json")
    for fn, expected in old["artifacts"].items():
        with (folder / fn).open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError("Snapshot changed")
    torch.set_num_threads(4)
    dtype = torch.float16 if device == "mps" else torch.float32
    tok = AutoTokenizer.from_pretrained(folder, local_files_only=True, trust_remote_code=False)
    codes = {}
    for digit in "012345678":
        codes[digit], = tok.encode(digit, add_special_tokens=False)
    if len(set(codes.values())) != len(codes):
        raise ValueError("Ambiguous digit alphabet")
    metadata = dict(name=model_id, revision=revision, device=device, dtype=str(dtype),
                    torch=str(torch.__version__), transformers=transformers.__version__,
                    source=digest(source), artifacts=old["artifacts"], system=system, codes=codes,
                    beam=3, attention="sdpa", cache=True, thinking=False, threads=4)
    out.mkdir(parents=True, exist_ok=True)
    info, log, final = out/"run.json", out/"pending.jsonl", out/"scores.jsonl.gz"
    if final.exists() or (info.exists() and read(info) != metadata):
        raise ValueError("Require fresh output directory or matching checkpoint")
    write(info, metadata)
    samples = read_rows(source)
    previous = read_rows(log) if log.exists() else []
    done = {r["key"] for r in previous}
    if len(done) != len(previous) or not done <= {s["key"] for s in samples}:
        raise ValueError("Bad checkpoint")
    model = AutoModelForCausalLM.from_pretrained(
        folder, local_files_only=True, use_safetensors=True, trust_remote_code=False,
        dtype=dtype, attn_implementation="sdpa").eval().to(device)
    with torch.inference_mode(), log.open("a") as f:
        for s in samples:
            if s["key"] in done:
                continue
            ids = prompt_tokens(tok, name, s["text"], system)
            start = monotonic()
            result = propose(model, torch, ids, codes, device, fields)
            elapsed_ms = round(1000*(monotonic()-start), 2)
            f.write(dump(dict(result, key=s["key"], tokens=len(ids), ids_sha=sha(dump(ids).encode()),
                              solve_ms=elapsed_ms))+"\n")
            f.flush()
            done.add(s["key"])
            if len(done) % 5 == 0:
                print(name, len(done), "/", len(samples), flush=True)
    jsonl(final, sorted(read_rows(log), key=lambda r: r["key"]))
    log.unlink()
    print(name, "complete", len(done), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=MODELS)
    parser.add_argument("out", type=Path)
    parser.add_argument("--device", default="mps", choices=["mps", "cpu"])
    parser.add_argument("--missing-time", action="store_true")
    args = parser.parse_args()
    if args.missing_time:
        from .missing_time import CASES, GRAMMAR, INSTRUCTION
        inference(args.out, args.name, args.device, CASES, GRAMMAR, INSTRUCTION)
    else:
        inference(args.out, args.name, args.device)
