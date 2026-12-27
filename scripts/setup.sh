#!/usr/bin/env bash
# Fetch the pinned benchmark harnesses and the coding tasks. Needs git, curl and uv. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p external
harness() {  # <directory> <commit>
    [ -d "external/$1" ] || git clone -q https://github.com/zapier/AutomationBench.git "external/$1"
    git -C "external/$1" checkout -q "$2"
    (cd "external/$1" && uv sync -q --frozen --python 3.13)
}
harness automationbench-1.0 4a8e1061254004d9dac807054eed33fad7d1ff14   # version 1.0.6, 600 public tasks
harness automationbench-1.5 e1d85becb7390225abee492e154712c9a2566098   # version 1.5.0.1, 30 public tasks
# LiveCodeBench tasks come from contest sites with unclear redistribution terms, so they are downloaded, not shipped.
F=external/livecodebench-test6.jsonl
[ -s "$F" ] || { curl -fL -o "$F.part" https://huggingface.co/datasets/livecodebench/code_generation_lite/resolve/main/test6.jsonl; mv "$F.part" "$F"; }
echo "bb4c364f71921c4495a6ad15abe1a927350b720009f4933e2e71f8af0f6fd1f5  $F" | sha256sum -c
sha256sum -c data/SHA256SUMS
echo "setup complete"
