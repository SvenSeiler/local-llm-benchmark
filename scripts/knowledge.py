"""Knowledge and German. `answer` asks the model, `grade` scores it. Exit code 3 = incomplete, start again.

omniscience: AA-Omniscience-Public v1.1, 300 questions, original prompts. The judge here was Claude Sonnet 5.5, so the
             values are comparable with each other but not with the table published by Artificial Analysis.
german:      MMLU-ProX-Lite German (200 of 588, seed 1234) + INCLUDE-base-44 German (all 139), zero-shot.
"""
import csv
import json
import os
import re
import sys
from pathlib import Path

from client import chat, model_under_test, read, run_all

DATA = Path(__file__).resolve().parent.parent / "data"
LIMIT = int(os.environ.get("LIMIT", "0"))   # for a quick trial run
GRADES = {"A": "correct", "B": "incorrect", "C": "partial", "D": "not_attempted"}


def load(test):
    if test == "omniscience":
        with open(DATA / "omniscience.csv", newline="", encoding="utf-8") as f:
            rows = [{**r, "id": r["question_id"]} for r in csv.DictReader(f)]
    else:
        rows = [json.loads(r) for r in (DATA / "german.jsonl").read_text(encoding="utf-8").splitlines()]
    return rows[:: len(rows) // LIMIT][:LIMIT] if LIMIT else rows


def messages(test, r):
    if test == "omniscience":
        system = (DATA / "omniscience-answer-prompt.txt").read_text(encoding="utf-8").format(domain=r["domain"], subtopic=r["subtopic"])
        return [{"role": "system", "content": system}, {"role": "user", "content": r["question"]}]
    options = "".join(f"{b}. {o}\n" for b, o in zip("ABCDEFGHIJ", r["options"]))
    return [{"role": "user", "content":
             'Denken Sie Schritt für Schritt nach und beenden Sie Ihre Antwort mit "Die Antwort ist (X)", '
             f"wobei X der richtige Buchstabe ist.\n\nFrage:\n{r['question']}\nOptionen:\n{options}"
             "Antwort: Denken wir Schritt für Schritt nach."}]


def letter(text):
    hits = re.findall(r"Die Antwort ist:?\s*\**\(?([A-J])\b", text)
    return hits[-1] if hits else None


def verdict(text):
    """The judge's grade. In unclear cases it explains first, the grade is then alone on the last line."""
    m = re.fullmatch(r"\W*([ABCD])\W*", (text.strip().splitlines() or [""])[-1])
    return m[1] if m else None


def judge(r, answer):
    if not answer.strip():   # the official template counts an empty answer as not attempted
        return {"grade": "not_attempted"}
    # no str.format: questions and answers contain curly braces
    parts = re.split(r"(\{question\}|\{target\}|\{predicted_answer\})", (DATA / "omniscience-judge-prompt.txt").read_text(encoding="utf-8"))
    values = {"{question}": r["question"], "{target}": r["answer"], "{predicted_answer}": answer.strip()}
    text = chat([{"role": "user", "content": "".join(values.get(p, p) for p in parts)}], base_url=os.environ["JUDGE_BASE_URL"],
                model=os.environ["JUDGE_MODEL"], key=os.environ.get("JUDGE_API_KEY", ""), temperature=0.0, timeout=300)["text"]
    if not (g := verdict(text)):
        raise ValueError(f"unreadable grade: {text[:80]!r}")
    return {"grade": GRADES[g]}


def main(step):
    out = Path(os.environ["OUT"])
    if step == "answer":
        return 3 if sum(run_all(load(t), out / f"{t}.jsonl", lambda r, t=t: model_under_test(messages(t, r))) for t in ("omniscience", "german")) else 0
    questions, answers = load("omniscience"), read(out / "omniscience.jsonl")
    if any(q["id"] not in answers for q in questions) or run_all(questions, out / "omniscience.grades.jsonl", lambda q: judge(q, answers[q["id"]]["text"]), 8):
        return 3
    grades = [read(out / "omniscience.grades.jsonl")[q["id"]]["grade"] for q in questions]
    print("omniscience:", {g: grades.count(g) for g in GRADES.values()})
    german, answers = load("german"), read(out / "german.jsonl")
    if any(q["id"] not in answers for q in german):
        return 3
    print("german:", sum(letter(answers[q["id"]]["text"]) == q["answer"] for q in german), "of", len(german))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
