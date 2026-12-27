"""python3 -m pytest -q     (tests marked with the coding data need scripts/setup.sh first)"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import aggregate
import coding
import knowledge


def raw(m):
    return json.loads((ROOT / f"results/per_task/{m}.json").read_text())


def test_published_numbers_follow_from_per_task_rows():
    s = aggregate.summarize(raw("glimmer15"))
    assert (s["tools_five_trials"]["solved_all_5"], s["tools_one_trial"]["solved"], s["coding"]["solved"]) == (20, 29, 28)
    assert s["knowledge"]["correct"] == 61 and s["german_pct"] == 78.2


def test_every_model_ran_the_same_tasks():
    for key, field in (("automationbench_1_0", "task"), ("automationbench_1_5", "task"), ("livecodebench", "question_id"), ("omniscience", "id"), ("german", "id")):
        sets = {frozenset(r[field] for r in d[key]) for d in map(raw, aggregate.MODELS) if key in d}
        assert len(sets) == 1, key


def test_mcnemar():
    assert aggregate.mcnemar([1] * 5, [0] * 5) == (5, 0, 0.0625)
    assert aggregate.mcnemar([1, 0], [1, 0])[2] == 1.0


def test_letter_and_verdict():
    assert knowledge.letter("Die Antwort ist (B). Nein: **Die Antwort ist (C)**") == "C"
    assert knowledge.letter("keine Ahnung") is None
    assert knowledge.verdict("Some reasoning.\n**B**") == "B" and knowledge.verdict("maybe A or B") is None


def test_code_extraction_and_grading():
    assert coding.extract_code("a\n```python\nx=1\n```\nb\n```text\ny\n```") == "x=1"
    assert coding.extract_code("no code") is None
    t = [{"input": "3\n", "output": "6\n"}]
    assert coding.grade("print(int(input())*2)", t) == ""
    assert coding.grade("print(5)", t) == "wrong answer"
    assert coding.grade("1/0", t) == "runtime error"
    assert coding.grade("while True: pass", t, timeout=0.5) == "timeout"


@pytest.mark.skipif(not coding.DATA.exists(), reason="run scripts/setup.sh first")
def test_coding_sample_is_the_published_one():
    assert sorted(t["id"] for t in coding.load()) == (ROOT / "config/livecodebench-tasks.txt").read_text().split()
