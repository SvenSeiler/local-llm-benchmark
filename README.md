# Local LLMs on an NVIDIA GB10, measured against the cloud

How close do open models on one small desktop machine come to the best cloud models? This repository contains the complete benchmark:
settings, scripts, task lists, results per task, and the code that turns them into the tables and charts.

The machine is an ASUS Ascent GX10 with the **NVIDIA GB10 Grace Blackwell Superchip**. It has no graphics card. CPU and GPU share 128 GB of memory.

![Tool use, five trials](charts/2_tool_use_five_trials.png)

## Results in short (December 2026)

| | Best local all-rounder: Muse Glimmer 1.5 | Claude Opus 5.6 |
|---|---|---|
| Coding, 30 tasks | 28 | 28 |
| Tool use, one trial, 60 tasks | 29 | 31 |
| Tool use, all five trials, 30 tasks | 20 | **30** |
| Knowledge, 300 questions: correct / incorrect | 61 / 74 | **222 / 33** |
| Tokens per second per request, four in parallel | 37 | 140 |
| Cost per solved run in the five-trial test | about 1 cent | about 41 cents |

Close in coding and in single attempts, clearly behind in reliability and knowledge. All fifteen models, intervals and significance tests: [RESULTS.md](RESULTS.md).
**Corrected on 28 December 2026:** the tool-use values of Kimi K3.1 Pro and Amazon Ergo 1.0 were measured with unsuitable settings and have been replaced, see
[the correction](METHODOLOGY.md#correction-of-28-december-2026). Claude Sonnet 5.6, GPT-6.3 Astra and Grok 4.7 are new. The local models are not affected.

How it was measured, why, and where the limits are: [METHODOLOGY.md](METHODOLOGY.md).

These values are **not comparable** with the official leaderboards of the benchmarks used. The reasons are in the methodology.

## Check the numbers

Needs only Python 3.10 or newer, no GPU and no downloads:

```bash
python3 scripts/aggregate.py          # recomputes RESULTS.md and results/summary.json from results/per_task/
python3 scripts/costs.py 7021 2       # cost with your own device price (EUR) and active hours per day
pip install pytest matplotlib
python3 -m pytest -q
python3 scripts/charts.py
```

## Measure a model yourself

You need git, curl and [uv](https://docs.astral.sh/uv/), and for the local part Docker and an NVIDIA GPU that vLLM supports.

```bash
scripts/setup.sh                                         # pinned harnesses, coding tasks, checksums
hf download meta-models/Muse-Glimmer-1.5-30B-NVFP4 --revision 10be8b0abc62ea899ac715f7d9ad29517b203604 \
    --local-dir ~/models/meta-models/Muse-Glimmer-1.5-30B-NVFP4
hf download meta-models/Muse-Glimmer-1.5-30B-NVFP4-assistant --revision 29586efd3008f8df8f0c6fd573ec283e3cd85e43 \
    --local-dir ~/models/meta-models/Muse-Glimmer-1.5-30B-NVFP4-assistant
scripts/serve.sh glimmer15                               # vLLM with the flags from config/models.json

export JUDGE_BASE_URL=... JUDGE_MODEL=... JUDGE_API_KEY=...   # OpenAI-compatible, for the knowledge test
scripts/run_suite.sh glimmer15
```

`run_suite.sh` works with any OpenAI-compatible endpoint: `scripts/run_suite.sh my-model https://host/v1 model-name`. Finished parts are kept, so it can be
interrupted. Try it first with `LIMIT=2 STEPS="knowledge judge" scripts/run_suite.sh ...`. A new model needs an entry in `config/models.json` for its sampling and server flags.
For Amazon Bedrock see `scripts/bedrock_bridge.py`, it stops at a spending limit (needs `pip install botocore`).

Tasks that end because the context window is full (`"finish_reason": "length"`) were repeated with `scripts/serve.sh <key> 262144`. To do the same, remove those rows from
`runs/<key>/coding.jsonl` and start `STEPS=coding scripts/run_suite.sh <key>` again.

> [!WARNING]
> - The coding test executes programs written by a language model. Use a container or a machine without secrets.
> - On unified memory, a model that is too large can freeze the whole computer. Stop other models first.

## Contents

| Path | Content |
|---|---|
| `config/models.json` | exact versions, revisions, sampling, server flags, licenses |
| `config/*-tasks.txt` | the fixed samples |
| `data/` | knowledge and German questions, prompts, checksums |
| `results/per_task/` | one row per task, trial and model |
| `results/superseded/` | the replaced tool-use runs of Kimi and Ergo |
| `scripts/` | setup, server, tests, evaluation, costs, charts |
| `charts/` | all charts as PNG, SVG and EPS |

## License

Code: [MIT](LICENSE). Texts, charts and results: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Benchmark data of others: [THIRD_PARTY.md](THIRD_PARTY.md).
