"""Offers one Amazon Bedrock model as an OpenAI-style chat endpoint for the benchmark, with a hard spending limit.

  BEDROCK_MODEL=global.amazon.ergo-1.0 python3 scripts/bedrock_bridge.py [port, default 8099]
  scripts/run_suite.sh ergo http://127.0.0.1:8099/v1 global.amazon.ergo-1.0

Requests go to $BEDROCK_URL/model/<id>/invoke with $BEDROCK_TOKEN as bearer token. The benchmark used the Bedrock
pass-through of a LiteLLM gateway. InvokeModel instead of Converse: with Converse, Kimi had problems with multi-turn
conversations and caching. Other settings: EFFORT, COST_LIMIT (USD), COST_FILE, FLEX=1, MAX_OUT.
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

URL = os.environ.get("BEDROCK_URL", "http://127.0.0.1:4000/bedrock")
MODEL, EFFORT = os.environ.get("BEDROCK_MODEL", "global.amazon.ergo-1.0"), os.environ.get("EFFORT", "high")
LIMIT = float(os.environ.get("COST_LIMIT", "5"))
LEDGER = Path(os.environ.get("COST_FILE", "runs/bedrock-cost.json"))
FLEX, WAIT = os.environ.get("FLEX") == "1", 15
MAX_OUT = int(os.environ.get("MAX_OUT", "98304"))   # like the window of the local models; Ergo was repeated with 131072
# USD per 1 million tokens, global profile, Bedrock price list of 25 December 2026
PRICES = {"global.amazon.ergo-1.0": {"input": 1, "output": 3, "read": 0.03, "write": 1.25},
          "global.moonshotai.kimi-k3.1": {"input": 4, "output": 20, "read": 0.2, "write": 5}}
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


def ask(d: dict) -> bytes:
    """Sends one request; overload is retried, everything else is a real error."""
    if ledger()["usd"] >= LIMIT:
        raise RuntimeError(f"spending limit of {LIMIT} USD reached")
    body = {k: d[k] for k in ("messages", "tools", "tool_choice", "parallel_tool_calls") if d.get(k) is not None}
    body |= {"reasoning_effort": EFFORT, "max_tokens": MAX_OUT} | ({"service_tier": "flex"} if FLEX else {})
    for attempt in range(8):
        try:
            r = urllib.request.Request(f"{URL}/model/{MODEL}/invoke", json.dumps(body).encode(), {
                "Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('BEDROCK_TOKEN', '')}"})
            with urllib.request.urlopen(r, timeout=3600) as a:
                reply = a.read()
            book(json.loads(reply)["usage"])
            return reply
        except urllib.error.HTTPError as e:
            text = e.read()[:300]
            if e.code not in (408, 429, 500, 502, 503, 504, 529) or attempt == 7:
                raise RuntimeError(f"HTTP {e.code} {text!r}") from e
            print(f"retry {attempt + 1}: HTTP {e.code} {text[:120]!r}", flush=True)
        except OSError as e:
            if attempt == 7:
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
