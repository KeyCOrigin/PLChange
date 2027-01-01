"""Network-free letter scoring with pinned local snapshots. Never load remote code."""
import argparse
from collections import defaultdict
from hashlib import file_digest
import math
import os
from pathlib import Path
import time

from ..audit.common import digest, jsonl, read_rows
from ..core.data import dump, read, write
from .cases import SYSTEM

MODELS = {
    "qwen": ("Qwen/Qwen2.5-0.5B-Instruct", "7ae557604adf67be50417f59c2c2f167def9a775"),
    "smol": ("HuggingFaceTB/SmolLM3-3B", "a07cc9a04f16550a088caea529712d1d335b0ac1")
}


BIT_SYSTEM = "Output exactly one digit, 0 or 1."
YES_SYSTEM = "Answer the question with Yes or No only."


def prompt_tokens(tokenizer, name, text, instruction=SYSTEM):
    # Disable SmolLM's default date stamp so cross-day inputs do not drift.
    system = instruction + (" /system_override" if name == "smol" else "")
    chat = [dict(role="system", content=system), dict(role="user", content=text)]
    return tokenizer.apply_chat_template(chat, tokenize=True, add_generation_prompt=True, enable_thinking=False)


def inference(source, out, name, folder, device, yes_no=False, bits=False):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      TOKENIZERS_PARALLELISM="false")
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    model_id, rev = MODELS[name]
    folder = folder or (Path.home() / ".cache/huggingface/hub" /
                        ("models--" + model_id.replace("/", "--")) / "snapshots" / rev)
    if not folder.is_dir():
        raise FileNotFoundError(f"Local snapshot required for {model_id} at {rev}")
    artifacts = {}
    for p in sorted(folder.iterdir()):
        if p.is_file() and p.suffix in {".safetensors", ".jinja", ".json", ".txt"}:
            with p.open("rb") as f:
                artifacts[p.name] = file_digest(f, "sha256").hexdigest()
    torch.set_num_threads(4)
    dtype = torch.float16 if device == "mps" else torch.float32
    tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    choices = ("Yes", "No") if yes_no else ("A", "B")
    if bits:
        choices = ("0", "1")
    instruction = BIT_SYSTEM if bits else YES_SYSTEM if yes_no else SYSTEM
    codes = [tokenizer.encode(letter, add_special_tokens=False) for letter in choices]
    if [len(x) for x in codes] != [1, 1] or codes[0] == codes[1]:
        raise ValueError("Expected two distinct single tokens")
    metadata = dict(name=model_id, revision=rev, device=device, dtype=str(dtype), threads=4,
                    torch=str(torch.__version__), transformers=transformers.__version__,
                    batch_limit=8, letters=codes, artifacts=artifacts, system=instruction,
                    source=digest(source), attention="sdpa", thinking=False, padding=False)
    out.mkdir(exist_ok=True, parents=True)
    log, info = out / "pending.jsonl", out / "run.json"
    if (out / "scores.jsonl.gz").exists():
        raise FileExistsError("Use a fresh output directory")
    if info.exists() and read(info) != metadata:
        raise ValueError("Run configuration changed")
    write(info, metadata)
    samples = read_rows(source)
    keys = {r["key"] for r in samples}
    if len(keys) != len(samples):
        raise ValueError("Duplicate prompt")
    previous = read_rows(log) if log.exists() else []
    done = {r["key"] for r in previous}
    if len(done) != len(previous) or not done <= keys:
        raise ValueError("Corrupt checkpoint")
    groups = defaultdict(list)
    for item in samples:
        tokens = prompt_tokens(tokenizer, name, item["text"], instruction)
        groups[len(tokens)].append((item["key"], tokens))
    model = AutoModelForCausalLM.from_pretrained(folder, local_files_only=True, use_safetensors=True,
                                                 dtype=dtype, attn_implementation="sdpa").eval().to(device)
    print(name, "unique", len(samples), "lengths", len(groups), flush=True)
    batch_id = 0
    with torch.inference_mode(), log.open("a") as f:
        for length, rows in sorted(groups.items()):
            for start in range(0, len(rows), 8):
                batch_id += 1
                batch = rows[start:start + 8]
                if all(k in done for k, _ in batch):
                    continue
                ids = torch.tensor([x for _, x in batch], dtype=torch.long, device=device)
                begin = time.monotonic()
                logits = model(input_ids=ids, use_cache=False, logits_to_keep=1).logits
                values = logits[:, 0, [code[0] for code in codes]].float().cpu().tolist()
                elapsed = round(1000 * (time.monotonic() - begin))
                if not all(math.isfinite(v) for pair in values for v in pair):
                    raise ValueError(f"Nonfinite logits at batch {batch_id}")
                for (key, _), (a, b) in zip(batch, values):
                    if key not in done:
                        f.write(dump(dict(key=key, **dict(zip(choices, (a, b))), tokens=length, batch=batch_id,
                                          batch_ms=elapsed)) + "\n")
                        done.add(key)
                f.flush()
                if batch_id % 25 == 0:
                    print(name, len(done), "/", len(keys), flush=True)
    if done != keys:
        raise ValueError("Missing prompts")
    jsonl(out / "scores.jsonl.gz", sorted(read_rows(log), key=lambda r: r["key"]))
    log.unlink()
    print(name, "complete", len(keys), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("name", choices=MODELS)
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--device", choices=("mps", "cpu"), default="mps")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--yes-no", action="store_true")
    mode.add_argument("--bits", action="store_true")
    args = parser.parse_args()
    inference(args.source, args.out, args.name, args.folder, args.device, args.yes_no, args.bits)
