"""LiveCodeBench, 30 medium and hard tasks (seed 1234) from the newest release file, graded by running the program.

Differences from the official runner: only tasks that read from stdin, at most 12 test cases per task, 6 seconds each,
and a lightly shortened version of the official prompt.

WARNING: this executes code written by a language model. Run it in a container or on a machine without secrets.
"""
import base64
import json
import os
import pickle
import random
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from client import model_under_test, read, run_all

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "external/livecodebench-test6.jsonl"


def decode_tests(raw):
    """Official encoding. pickle can run code: setup.sh checks the file's SHA-256 before it is ever read here."""
    try:
        return json.loads(raw)
    except ValueError:
        return json.loads(pickle.loads(zlib.decompress(base64.b64decode(raw))))


def load(n=30, seed=1234):
    pool = []
    with DATA.open(encoding="utf-8") as f:
        for r in map(json.loads, f):
            if not json.loads(r.get("metadata") or "{}").get("func_name") and r["difficulty"] in ("medium", "hard"):
                pool.append({"id": r["question_id"], "content": r["question_content"], "raw": (r["public_test_cases"], r["private_test_cases"])})
    tasks = random.Random(seed).sample(sorted(pool, key=lambda p: p["id"]), n)
    return [{"id": t["id"], "content": t["content"], "tests": [x for r in t["raw"] for x in decode_tests(r)]} for t in tasks]


def messages(content):
    return [{"role": "system", "content": "You are an expert Python programmer. You will be given a question (problem specification) and will "
             "generate a correct Python program that matches the specification and passes all tests."},
            {"role": "user", "content": f"### Question:\n{content}\n\n### Format: Read the inputs from stdin solve the problem and write the "
             "answer to stdout (do not directly test on the sample inputs). Enclose your code within delimiters as follows. Ensure that when the "
             "python program runs, it reads the inputs, runs the algorithm and writes output to STDOUT.\n```python\n# YOUR CODE HERE\n```\n\n"
             "### Answer: (use the provided format with backticks)\n\n"}]


def extract_code(text):
    """Last ```python block, otherwise the last block of any kind."""
    blocks = [b.partition("\n") for b in text.split("```")[1::2]]
    python = [body for lang, _, body in blocks if lang.strip().lower() in ("python", "python3", "py")]
    return next((b.strip() for b in reversed(python or [body or lang for lang, _, body in blocks])), None) or None


def grade(code, tests, timeout=6.0, max_tests=12):
    lines = lambda s: [x.rstrip() for x in s.rstrip().splitlines()]
    with tempfile.TemporaryDirectory(prefix="lcb_") as tmp:
        program = Path(tmp) / "solution.py"
        program.write_text(code, encoding="utf-8")
        for t in tests[:max_tests]:
            try:
                p = subprocess.run([sys.executable, str(program)], input=t["input"], capture_output=True, text=True, timeout=timeout, cwd=tmp)
            except subprocess.TimeoutExpired:
                return "timeout"
            if p.returncode:
                return "runtime error"
            if lines(p.stdout) != lines(t["output"]):
                return "wrong answer"
    return ""


def solve(task):
    r = model_under_test(messages(task["content"]))
    code = extract_code(r["text"])
    reason = grade(code, task["tests"]) if code else "no code block"
    return {**r, "passed": not reason, "fail_reason": reason}


if __name__ == "__main__":
    out, tasks = Path(os.environ["OUT"]) / "coding.jsonl", load(int(os.environ.get("LIMIT") or 30))
    errors = run_all(tasks, out, solve)
    print("coding:", sum(r["passed"] for r in read(out).values()), "of", len(tasks))
    sys.exit(3 if errors else 0)
