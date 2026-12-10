"""LLM backends for agents, and how their thinking is accounted for.

Clock rule (user, 2026-12-10): the game runs on physical time only. While an agent waits for
its model, the simulation does not advance (the runners call `act()` synchronously), so
thinking costs no physical time. Thinking is measured separately, per decision:

- `wall_s`: wall-clock seconds the agent waited for its answer (client side, includes queueing
  behind other agents' requests);
- `server_s` / `load_s`: the server's own total and model-load time;
- `prompt_tokens`, `prompt_cached_tokens`: input tokens, and how many came from the cache;
- `output_tokens`: all generated tokens. Measured with Ollama 0.40.14: this count INCLUDES the
  thinking tokens (gemma4:12b, same prompt: 29 tokens without thinking, 394 with);
- `thinking_tokens_est`: Ollama reports no separate thinking count and has no tokenize
  endpoint, so this is output_tokens × thinking chars / (thinking + answer chars). An estimate.

Records go into the run log as `{"type": "cognition", ...}` lines via `World.record_cognition`;
`analysis.timeline` sums them per agent. They never affect the game state or replay.
"""
from __future__ import annotations

import json
import time
import urllib.request


def usage_from_ollama(resp: dict, wall_s: float) -> dict:
    msg = resp.get("message", {})
    thinking = msg.get("thinking") or ""
    answer = (msg.get("content") or "") + json.dumps(msg.get("tool_calls") or [])
    out_tokens = int(resp.get("eval_count") or 0)
    denom = len(thinking) + len(answer)
    return {
        "wall_s": round(wall_s, 3),
        "server_s": round((resp.get("total_duration") or 0) / 1e9, 3),
        "load_s": round((resp.get("load_duration") or 0) / 1e9, 3),
        "prompt_tokens": int(resp.get("prompt_eval_count") or 0),
        "prompt_cached_tokens": int(resp.get("prompt_eval_cached_count") or 0),
        "output_tokens": out_tokens,
        "thinking_chars": len(thinking),
        "answer_chars": len(answer),
        "thinking_tokens_est": int(round(out_tokens * len(thinking) / denom)) if denom else 0,
    }


class OllamaBackend:
    """Minimal Ollama chat client (standard library HTTP). `chat` returns (message, usage)."""

    def __init__(self, model: str, host: str = "http://localhost:11434", num_ctx: int = 8192,
                 seed: int | None = None, timeout: float = 600.0):
        self.model, self.host, self.num_ctx, self.seed, self.timeout = model, host, num_ctx, seed, timeout

    def _post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(self.host + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read())

    def chat(self, messages: list[dict], tools: list[dict] | None = None, think: bool | str | None = False):
        opts = {"num_ctx": self.num_ctx}
        if self.seed is not None:
            opts["seed"] = self.seed
        body = {"model": self.model, "messages": messages, "stream": False, "think": think, "options": opts}
        if tools:
            body["tools"] = tools
        t = time.time()
        resp = self._post("/api/chat", body)
        return resp.get("message", {}), usage_from_ollama(resp, time.time() - t)
