"""Optional same-message local Qwen baseline. No download. Use an empty result folder."""
import argparse
from pathlib import Path
import time

from plcbench.model import LocalModel
from plcbench.repair_xml import public_answer
from plcbench.router import LIMIT
from plcbench.workspace import sha, write
from scripts.agent_xml import run


def local(directory, weights):
    import torch
    q = LocalModel(weights, "xml-json")
    q.config["decoding"] = "greedy free text, stop at first closing brace"
    q.config["max_new_tokens"] = LIMIT
    write(directory / "model.json", q.config)
    def choose(message):
        start = time.monotonic()
        x = q.tokenizer.apply_chat_template([{"role": "user", "content": message}], tokenize=True,
                                            add_generation_prompt=True, return_tensors="pt", return_dict=True)
        with torch.inference_mode():
            tokens = q.model.generate(**x, do_sample=False, max_new_tokens=LIMIT,
                                      tokenizer=q.tokenizer, stop_strings=["}"], temperature=None,
                                      top_k=None, top_p=None, pad_token_id=q.tokenizer.eos_token_id)
        n = x.input_ids.shape[-1]
        text = q.tokenizer.decode(tokens[0, n:], skip_special_tokens=True)
        return public_answer(dict(answer=text, prompt=sha(message.encode()), input=n,
                                  output=len(tokens[0])-n, ms=round((time.monotonic()-start)*1000)))
    run(directory, live=True, chooser=choose)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("weights", type=Path)
    args = p.parse_args()
    local(args.folder, args.weights)
