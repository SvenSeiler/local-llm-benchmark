"""Minimal chat client and a resumable task loop, standard library only."""
import json
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


def chat(messages, *, base_url, model, key="", temperature=None, body=None, timeout=36000, **extra):
    """One request. No max_tokens: the model may think until it is done, only the context window ends it."""
    data = {"model": model, "messages": messages, **({} if temperature is None else {"temperature": temperature}), **extra, **(body or {})}
    req = urllib.request.Request(f"{base_url}/chat/completions", json.dumps(data).encode(),
                                 {"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    c = d["choices"][0]
    return {"text": c["message"].get("content") or "", "finish_reason": c.get("finish_reason") or "",
            "tokens": (d.get("usage") or {}).get("completion_tokens", 0), "seconds": round(time.perf_counter() - start, 1)}


def model_under_test(messages):
    """Endpoint and settings from the environment, as set by run_suite.sh."""
    body = json.loads(os.environ.get("EXTRA_BODY") or "{}")
    local = {"seed": 1234, "temperature": 1.0} if body else {}   # cloud models keep the provider's sampling
    return chat(messages, base_url=os.environ["BASE_URL"], model=os.environ["MODEL"], key=os.environ.get("OPENAI_API_KEY", ""), body=body, **local)


def read(path: Path) -> dict:
    return {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())} if path.exists() else {}


def run_all(tasks, path: Path, one, parallel=4) -> int:
    """Calls one(task) for every task without a stored row, saves each row at once and returns the number of errors."""
    done, errors = read(path), 0
    todo = [t for t in tasks if t["id"] not in done]
    print(f"{path.name}: {len(tasks) - len(todo)} kept, {len(todo)} to do", flush=True)
    with ThreadPoolExecutor(parallel) as pool, path.open("a", encoding="utf-8") as f:
        jobs = {pool.submit(one, t): t for t in todo}
        for j in as_completed(jobs):
            try:
                f.write(json.dumps({"id": jobs[j]["id"], **j.result()}, ensure_ascii=False) + "\n")
                f.flush()
            except Exception as e:   # no row = the next start tries it again
                errors += 1
                print(f"  ERROR {jobs[j]['id']}: {e!r}"[:250], flush=True)
    return errors
