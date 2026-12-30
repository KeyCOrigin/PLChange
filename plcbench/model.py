"""One-token tool policy. Import ML libraries only when running local inference."""
import hashlib
import math
import string

from .lab import options
from .logic import equal
from .workspace import dump, sha

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
REV = "7ae557604adf67be50417f59c2c2f167def9a775"
WEIGHTS = "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe"
ASSETS = {
    "config.json": "18e18afcaccafade98daf13a54092927904649e1dd4eba8299ab717d5d94ff45",
    "tokenizer.json": "c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539",
    "tokenizer_config.json": "5b5d4f65d0acd3b2d56a35b56d374a36cbc1c8fa5cf3b3febbbfabf22f359583",
}
PROTOCOLS = ("open", "guarded", "rotated", "words", "words-rotated")


def menu(job, log, remaining, protocol):
    if protocol not in PROTOCOLS:
        raise ValueError("Unknown policy protocol")
    actions = options(log)
    if protocol != "open":
        # Only defer submission. When it is available, never suppress a verdict.
        ready = (log.get("diff", {}).get("removed") or log.get("search", {}).get("closed")
                 or log.get("simulate", {}).get("first"))
        if not ready:
            actions = {k: v for k, v in actions.items() if v[0] != "submit"}
        elif protocol.endswith("rotated"):
            # Counterfactual: rotate just the three terminal options, keeping tools unchanged.
            actions["Submit risk"] = actions.pop("Submit risk")
        if not actions:
            raise ValueError("No supported action within the scan limit")
        if ready and protocol.startswith("words"):
            tokens = {"Submit risk": "risk", "Submit preserved": "same",
                      "Submit rejected": "reject", "Check both versions from initial state": "check"}
            choices = {tokens[k]: v for k, v in actions.items()}
            prompt = (
                "Audit the PLC update. Classify the measured evidence. "
                "Use reject when a variable was removed. Use risk for a first differing output "
                "during simulation. Use same when exhaustive search is closed with no difference. "
                "The optional check action compares cold starts.\n"
                f"Program: {dump(job)}\nObservations: {dump(log)}\nRemaining: {remaining}\n"
                f"Select one word from: {', '.join(choices)}."
            )
            return prompt, choices
    choices = dict(zip(string.ascii_uppercase, actions.values()))
    labels = "\n".join(f"{key}. {text}" for key, text in zip(choices, actions))
    prompt = (
        "You are reviewing a PLC program update. Choose your next action. "
        "A final report requires evidence. Inspect removed coils first, then check cold start. "
        "If any internal coil was removed, submit rejected. Otherwise search for a difference. "
        "If search gives a prefix and suffix, simulate them before submitting risk. "
        "If search is closed without a difference, submit preserved. If search is incomplete, "
        "increase depth. Budget includes submission.\n"
        f"Program: {dump(job)}\nObservations: {dump(log)}\nRemaining: {remaining}\n"
        f"{labels}\nRespond only with the letter of your next action."
    )
    return prompt, choices


def verify_decision(job, log, remaining, config, event):
    """Rebuild the menu and verify recorded selection, without claiming to rerun inference."""
    prompt, choices = menu(job, log, remaining, config["protocol"])
    d = event["decision"]
    logits = d["logits"]
    if (d["prompt_sha256"] != sha(prompt.encode()) or set(logits) != set(choices)
            or not all(type(v) in (int, float) and math.isfinite(v) for v in logits.values())):
        raise ValueError("Model context mismatch")
    pick = max(choices, key=logits.get)
    if pick != d["selected"] or not equal(choices[pick], [event["tool"], event["args"]]):
        raise ValueError("Action differs from recorded selection")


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

    def __call__(self, job, log, remaining):
        prompt, choices = menu(job, log, remaining, self.config["protocol"])
        logits, n = self.rank(prompt, choices)
        chosen = max(logits, key=logits.get)
        return (*choices[chosen], dict(selected=chosen, logits=logits, prompt_sha256=sha(prompt.encode()),
                                       input_tokens=n))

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
