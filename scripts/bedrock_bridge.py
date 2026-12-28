"""Offers one Amazon Bedrock model as an OpenAI-style chat endpoint for the benchmark, with a hard spending limit.

  BEDROCK_MODEL=global.amazon.ergo-1.0 python3 scripts/bedrock_bridge.py [port, default 8099]
  scripts/run_suite.sh ergo http://127.0.0.1:8099/v1 global.amazon.ergo-1.0

Requests go to $BEDROCK_URL/model/<id>/... with $BEDROCK_TOKEN as bearer token. The benchmark used the Bedrock
pass-through of a LiteLLM gateway. Kimi uses InvokeModel, because it had problems with multi-turn conversations and
caching over Converse. The models in CONVERSE use Converse, because InvokeModel drops the reasoning blocks of Ergo and
Grok, and these have to go back to the model between two tool steps. Requests without tools are streamed there (needs
botocore). Other settings: EFFORT, COST_LIMIT (USD), COST_FILE, FLEX=1 (Kimi only), MAX_OUT.
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

URL = os.environ.get("BEDROCK_URL", "http://127.0.0.1:4000/bedrock")
MODEL, EFFORT = os.environ.get("BEDROCK_MODEL", "global.amazon.ergo-1.0"), os.environ.get("EFFORT", "high")
LIMIT = float(os.environ.get("COST_LIMIT", "5"))
LEDGER = Path(os.environ.get("COST_FILE", "runs/bedrock-cost.json"))
FLEX, WAIT = os.environ.get("FLEX") == "1" and MODEL.startswith("global.moonshotai"), 15
MAX_OUT = int(os.environ.get("MAX_OUT", "98304"))   # like the window of the local models; Ergo was repeated with 131072
# USD per 1 million tokens, global profile, Bedrock price lists of 25 and 28 December 2026
PRICES = {"global.amazon.ergo-1.0": {"input": 1, "output": 3, "read": 0.03, "write": 1.25},
          "global.moonshotai.kimi-k3.1": {"input": 4, "output": 20, "read": 0.2, "write": 5},
          "global.xai.grok-4.7": {"input": 2, "output": 6, "read": 0.5, "write": 2},
          "global.openai.gpt-6.3-astra": {"input": 8, "output": 40, "read": 0.4, "write": 10}}
CONVERSE = {"global.openai.gpt-6.3-astra", "global.xai.grok-4.7", "global.amazon.ergo-1.0"}
SAMPLING = {"global.amazon.ergo-1.0": {"temperature": 1.0, "top_p": 0.99}}   # model card; inferenceConfig rejects them
originals: dict[str, list] = {}   # first tool-call id -> original answer, so that reasoning stays in the conversation
lock = threading.Lock()


def cost(u: dict, p: dict, factor: float) -> float:
    d = u.get("prompt_tokens_details") or {}
    read, write = d.get("cached_tokens") or 0, d.get("cache_write_tokens") or 0
    return factor * ((u["prompt_tokens"] - read - write) * p["input"] + read * p["read"]
                     + write * p["write"] + u["completion_tokens"] * p["output"]) / 1e6


def ledger() -> dict:
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else {"usd": 0.0, "requests": 0, "input": 0, "cache": 0, "output": 0}


def book(u: dict):
    with lock:
        k = ledger()
        for field, value in (("usd", cost(u, PRICES[MODEL], 0.5 if FLEX else 1)), ("requests", 1), ("input", u["prompt_tokens"]),
                           ("cache", (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0), ("output", u["completion_tokens"])):
            k[field] = k.get(field, 0) + value
        new = LEDGER.with_suffix(".new")
        new.write_text(json.dumps(k))
        new.replace(LEDGER)


def _text(c) -> str:
    return c if isinstance(c, str) else "".join(t.get("text", "") for t in c or [])


def _input(raw) -> dict:
    """Converse only accepts objects in the history, but models also write broken JSON."""
    try:
        d = json.loads(raw or "{}") if isinstance(raw, str) else raw
    except ValueError:
        d = None
    return d if isinstance(d, dict) else {"invalid_json": raw}


def to_converse(d: dict) -> dict:
    system, messages = [], []
    for m in d["messages"]:
        calls = m.get("tool_calls") or []
        if m["role"] in ("system", "developer"):
            system.append({"text": _text(m["content"])})
            continue
        if m["role"] == "tool":
            parts = [{"toolResult": {"toolUseId": m["tool_call_id"], "content": [{"text": _text(m["content"]) or "(empty)"}]}}]
        elif calls and calls[0]["id"] in originals:
            parts = originals[calls[0]["id"]]
        else:
            parts = [{"text": t}] if (t := _text(m.get("content"))) else []
            parts += [{"toolUse": {"toolUseId": c["id"], "name": c["function"]["name"], "input": _input(c["function"]["arguments"])}} for c in calls]
        role = "assistant" if m["role"] == "assistant" else "user"
        if messages and messages[-1]["role"] == role:
            messages[-1]["content"] = messages[-1]["content"] + parts
        elif parts:
            messages.append({"role": role, "content": parts})
    body = {"messages": messages, "inferenceConfig": {"maxTokens": MAX_OUT},
            "additionalModelRequestFields": {"reasoning": {"effort": EFFORT}, **SAMPLING.get(MODEL, {})}}
    if system:
        body["system"] = system
    if d.get("tools"):
        body["toolConfig"] = {"tools": [{"toolSpec": {"name": f["name"], "description": f.get("description") or f["name"], "inputSchema": {"json": f["parameters"]}}}
                                        for f in (t["function"] for t in d["tools"])]}
    return body


def from_converse(a: dict) -> dict:
    parts, u = a["output"]["message"]["content"], a["usage"]
    calls = [t["toolUse"] for t in parts if "toolUse" in t]
    if calls:
        originals[calls[0]["toolUseId"]] = [{"toolUse": {**t["toolUse"], "input": _input(t["toolUse"]["input"])}} if "toolUse" in t else t for t in parts]
    read, write = u.get("cacheReadInputTokens") or 0, u.get("cacheWriteInputTokens") or 0
    m = {"role": "assistant", "content": "".join(t.get("text", "") for t in parts) or None}
    if calls:
        m["tool_calls"] = [{"id": c["toolUseId"], "type": "function", "function": {
            "name": c["name"], "arguments": (c["input"] or "{}") if isinstance(c["input"], str) else json.dumps(c["input"])}} for c in calls]
    return {"id": f"chatcmpl-{uuid.uuid4().hex}", "created": int(time.time()), "object": "chat.completion", "model": MODEL,
            "choices": [{"index": 0, "message": m, "finish_reason": {"tool_use": "tool_calls", "max_tokens": "length", "end_turn": "stop"}.get(a["stopReason"], a["stopReason"])}],
            "usage": {"prompt_tokens": u["inputTokens"] + read + write, "completion_tokens": u["outputTokens"],
                      "total_tokens": u["inputTokens"] + read + write + u["outputTokens"],
                      "prompt_tokens_details": {"cached_tokens": read, "cache_write_tokens": write}}}


def read_stream(a) -> dict:
    """Joins a Converse stream (without tools) into a normal answer. Incomplete = OSError."""
    from botocore.eventstream import EventStreamBuffer
    buffer, text, stop, usage = EventStreamBuffer(), "", None, None
    while chunk := getattr(a, "read1", a.read)(65536):
        buffer.add_data(chunk)
        for e in buffer:
            d = json.loads(e.payload or b"{}")
            if e.headers.get(":message-type") != "event":
                raise OSError(f"stream aborted: {e.headers} {d}")
            text += d.get("delta", {}).get("text", "")
            stop, usage = d.get("stopReason", stop), d.get("usage", usage)
    if not stop or not usage:
        raise OSError("stream ended without a final event")
    return {"output": {"message": {"content": [{"text": text}]}}, "stopReason": stop, "usage": usage}


def ask(d: dict) -> bytes:
    """Sends one request; overload is retried, everything else is a real error."""
    if ledger()["usd"] >= LIMIT:
        raise RuntimeError(f"spending limit of {LIMIT} USD reached")
    body = {k: d[k] for k in ("messages", "tools", "tool_choice", "parallel_tool_calls") if d.get(k) is not None}
    body |= {"reasoning_effort": EFFORT, "max_tokens": MAX_OUT} | ({"service_tier": "flex"} if FLEX else {})
    converse = MODEL in CONVERSE
    stream = converse and not d.get("tools")   # Grok can fall silent for good in the middle of long reasoning
    if converse:
        body = to_converse(d)
    path = "converse-stream" if stream else "converse" if converse else "invoke"
    for attempt in range(8):
        try:
            r = urllib.request.Request(f"{URL}/model/{MODEL}/{path}", json.dumps(body).encode(), {
                "Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('BEDROCK_TOKEN', '')}",
                "x-litellm-timeout": "3600"})   # otherwise the gateway cuts long reasoning after 600 s
            with urllib.request.urlopen(r, timeout=300 if stream else 3600) as a:
                reply = read_stream(a) if stream else a.read()
            if converse:
                reply = json.dumps(from_converse(reply if stream else json.loads(reply))).encode()
            book(json.loads(reply)["usage"])
            return reply
        except urllib.error.HTTPError as e:
            text = e.read()[:300]
            if e.code not in (408, 429, 500, 502, 503, 504, 529) or attempt == 7:
                raise RuntimeError(f"HTTP {e.code} {text!r}") from e
            print(f"retry {attempt + 1}: HTTP {e.code} {text[:120]!r}", flush=True)
        except OSError as e:
            if stream:   # silent for 300 s: book the highest possible cost, try once more
                book({"prompt_tokens": 0, "completion_tokens": MAX_OUT})
            if attempt == (1 if stream else 7):
                raise
            print(f"retry {attempt + 1}: {e!r}", flush=True)
        time.sleep(WAIT * 2 ** min(attempt, 4))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def reply(self, code: int, b: bytes):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self.reply(200, json.dumps({"object": "list", "data": [{"id": MODEL, "object": "model"}]}).encode())

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        try:
            self.reply(200, ask(d))
        except Exception as e:  # make every failure visible, the benchmark would silently count 0 points
            print(f"ERROR {time.time():.0f} {e!r}", flush=True)
            self.reply(400, json.dumps({"error": {"message": f"bridge: {e!r}"}}).encode())


def server(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    server(int(sys.argv[1]) if len(sys.argv) > 1 else 8099).serve_forever()
