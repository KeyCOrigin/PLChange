"""Opt-in text-only model calls. No key in command arguments, messages or logs."""
from decimal import Decimal
import http.client
import json
import math
import os
from pathlib import Path
import time

from ..core.data import dump, read, sha, write

MODELS = {"qwen": "qwen/qwen3.8-flash", "deepseek": "deepseek/deepseek-v4.1-flash"}
LIMIT = 192


def request(model, prompt):
    return dict(model=MODELS[model], messages=[{"role": "user", "content": prompt}],
                max_tokens=LIMIT, temperature=0, reasoning={"effort": "none"},
                provider={"max_price": {"prompt": 1, "completion": 3}},
                response_format={"type": "json_object"})


def transport(body):
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise ValueError("Set OPENROUTER_API_KEY in the calling process")
    conn = http.client.HTTPSConnection("openrouter.ai", timeout=30)
    try:
        conn.request("POST", "/api/v1/chat/completions", body,
                     {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        response = conn.getresponse()
        if response.status != 200:
            return dict(error=f"http_{response.status}")
        data = json.loads(response.read(512000))
        if "error" in data:
            return dict(error="provider_error")
        choice, usage = data["choices"][0], data["usage"]
        return dict(answer=choice["message"].get("content") or "", finish=choice["finish_reason"],
                    model=data["model"], provider=data.get("provider"), cost=usage["cost"],
                    input=usage["prompt_tokens"], output=usage["completion_tokens"])
    finally:
        conn.close()


class Router:
    """A shared cache and reservation ledger per experiment directory (Unix)."""
    def __init__(self, directory, cap, send=transport):
        self.path = Path(directory)
        self.cap = Decimal(str(cap))
        if not self.cap.is_finite() or self.cap <= 0:
            raise ValueError("Give a positive USD cap")
        self.send = send
        self.path.mkdir(parents=True, exist_ok=True, mode=0o700)

    def call(self, model, prompt, trial):
        import fcntl
        body = dump(request(model, prompt)).encode()
        if len(body) > 16000:
            raise ValueError("Prompt too long")
        fingerprint = sha(body)
        path = self.path / (sha(dump([trial, fingerprint]).encode()) + ".json")
        # Pessimistic byte bound plus wrapper margin at configured route price ceilings.
        reserve = Decimal(len(body) + 1024 + 3 * LIMIT) / Decimal(1000000)
        with (self.path / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if path.exists():
                result = read(path)
                if result.get("pending"):
                    raise RuntimeError("Unresolved reservation. Check usage before retrying.")
                return result
            spent = sum(Decimal(str(read(p)["charged"])) for p in self.path.glob("*.json"))
            if spent + reserve > self.cap:
                raise RuntimeError("Local USD budget exhausted")
            if self.send is transport and not os.environ.get("OPENROUTER_API_KEY", "").strip():
                raise ValueError("Missing API key")
            write(path, {"pending": True, "charged": str(reserve)})
            start = time.monotonic()
            try:
                result = self.send(body)
                if "error" not in result:
                    cost = result["cost"]
                    if type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0:
                        raise ValueError("Invalid cost")
            except Exception as exc:
                result = dict(error=type(exc).__name__)
            result.update(ms=round(1000*(time.monotonic()-start)), request=fingerprint,
                          charged=str(result.get("cost", reserve)))
            tmp = path.with_suffix(".tmp")
            write(tmp, result)
            tmp.replace(path)
            if Decimal(result["charged"]) > reserve:
                raise RuntimeError("Route exceeded price estimate. Inspect ledger.")
            return result
