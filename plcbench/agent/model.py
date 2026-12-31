"""Optional offline Qwen ranking for the interactive policies."""
import hashlib

from ..core.data import sha

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
REV = "7ae557604adf67be50417f59c2c2f167def9a775"
WEIGHTS = "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe"
ASSETS = {
    "config.json": "18e18afcaccafade98daf13a54092927904649e1dd4eba8299ab717d5d94ff45",
    "tokenizer.json": "c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539",
    "tokenizer_config.json": "5b5d4f65d0acd3b2d56a35b56d374a36cbc1c8fa5cf3b3febbbfabf22f359583",
}


class LocalModel:
    def __init__(self, folder, protocol):
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer

        with (folder / "model.safetensors").open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        assets = {k: sha((folder / k).read_bytes()) for k in ASSETS}
        if digest != WEIGHTS or assets != ASSETS:
            raise ValueError(f"Expected {MODEL} weights and tokenizer at {REV}")
        torch.set_num_threads(4)
        self.tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            folder, local_files_only=True, dtype=torch.float32,
            attn_implementation="sdpa", use_safetensors=True).eval()
        unit = "tokens" if protocol.startswith("words") else "letters"
        self.config = dict(kind="model", name=MODEL, revision=REV, weights=digest, protocol=protocol,
                           transformers=transformers.__version__, torch=str(torch.__version__),
                           decoding=f"argmax over offered action {unit}; one forward pass per step",
                           device="cpu", dtype="float32", threads=4,
                           assets=assets)


    def rank(self, prompt, choices):
        """Score arbitrary single-token actions without building an audit menu."""
        import torch
        messages = [{"role": "user", "content": prompt}]
        inputs = self.tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
                                                    return_tensors="pt", return_dict=True)
        with torch.inference_mode():
            scores = self.model(**inputs, use_cache=False, logits_to_keep=1).logits[0, -1]
        logits = {}
        for letter in choices:
            token, = self.tokenizer.encode(letter, add_special_tokens=False)
            logits[letter] = float(scores[token])
        return logits, inputs["input_ids"].shape[-1]
