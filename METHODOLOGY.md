# Methodology

What was measured, how, and why it was done this way. Results: [RESULTS.md](RESULTS.md).

## The question

Which openly available models run well enough on one small machine to take over real work, and how far are they from the
best cloud models? "Real work" here means: using tools (calling the APIs of business software in several steps), writing code,
and answering questions without making things up.

## The machine

| | |
|---|---|
| Device | ASUS Ascent GX10, the ASUS version of the NVIDIA DGX Spark |
| Chip | NVIDIA GB10 Grace Blackwell Superchip: 20 Arm cores and a Blackwell GPU in one package |
| Memory | 128 GB LPDDR5x, shared by CPU and GPU (unified memory), 273 GB/s; 121 GiB visible to the system |
| Software | Ubuntu 24.04.5, kernel 6.17.0-1029-nvidia, driver 580.173.02, Docker 29.6.2 |
| Inference | vLLM 0.36.0rc1.dev481 (`vllm/vllm-openai:nightly-20261221`, digest `sha256:c534500999cf8deb479e2951b207196cc1ad692f49007501c7d6de431f9ab258`), PyTorch 2.14.0+cu132 |

There is no graphics card with its own memory. The large shared memory decides which models fit, the bandwidth of 273 GB/s
limits how fast they write: for every token, the active weights have to be read once. That is why all local models here are
quantized (weights stored with 4 or 8 bits) and use speculative decoding (a small helper predicts tokens, the large model checks them).

The two models marked "previous setup" ran in the vLLM image of 9 August 2026 (`nightly-aarch64`, digest `sha256:01945934eb69…`),
because that was the setup in daily use. Their values show that setup, not the best these models can do.

## The tests

| Test | Size | Counts as solved | Why this test |
|---|---|---|---|
| [AutomationBench](https://github.com/zapier/AutomationBench) 1.5.0.1 | 30 public tasks, 5 trials each | all 5 trials pass | Business workflows across simulated apps, checked by comparing the final state with the expected state. Five trials show reliability, not luck. |
| AutomationBench 1.0.6 | 60 of 600 public tasks, 10 per domain, 1 trial | the trial passes | A second, larger set of other tasks, so the verdict does not rest on 30 tasks alone. |
| [LiveCodeBench](https://livecodebench.github.io) | 30 medium and hard tasks, 1 trial | the program passes the test cases | Contest tasks from the newest release file, checked by running the program. |
| [AA-Omniscience-Public](https://huggingface.co/datasets/ArtificialAnalysis/AA-Omniscience-Public-v1.1) v1.1 | 300 questions | graded as correct, partial, incorrect or not attempted | Separates "knows it", "admits not knowing" and "makes something up". |
| MMLU-ProX-Lite German and INCLUDE German | 200 + 139 multiple-choice questions | correct letter | Knowledge asked in German. It does not measure writing style. |
| Speed test | 400 and 1,500 output tokens; 1, 4 and 8 requests | – | Tokens per second on the GB10. |

Only published benchmarks with fixed versions were used, no home-made tests. Anyone can check the tasks, and nobody has to trust my taste.

**Samples instead of full runs.** A local model still needs about 10 to 16 hours for this set. The samples were drawn once with seed 1234,
stored, and are identical for every model. The price is a larger margin of error, which is why intervals are shown everywhere.

## Same conditions for all models

- **Same tasks**, checked by a test in this repository.
- **Context window 98,304 tokens** for local models, four requests at a time, one local measurement at a time.
- **No token limit.** Reasoning models think at different lengths. A limit would punish thorough models and measure the limit, not the model.
- **Runs that only failed because the window was full** were repeated once with 262,144 tokens, and the new value counts. This affected mostly
  coding (up to 8 of 30 tasks for a model). The values with the smaller window are in `results/summary.json` as `solved_98k_window` and in the per-task files as `first_passed`.
  Ergo was repeated with 131,072 output tokens, the maximum on Bedrock. Limits that belong to a test (50 steps in AutomationBench) were kept.
- **Endless loops** are stopped when a pattern of up to 200 tokens repeats 100 times (vLLM `repetition_detection`). They count as not solved.
- **Sampling and reasoning level as recommended by the maker**, not one setting for all. Exact values: `config/models.json`.
- **Cloud models** ran with effort "high" and the sampling defaults of the provider.

### How the cloud models were called

- **Claude Opus 5.6 and Claude Haiku 5.5** ran through Claude Code on a subscription: one fresh process per conversation, without plugins, memory or built-in tools.
  The tools of the benchmark were connected via MCP. A short preamble by Claude Code (date, operating system) and a larger context window remained.
  This connector is not part of the repository: subscription access is meant for a person's own use. To repeat it, use the Claude API with any OpenAI-compatible gateway.
- **Kimi K3.1 Pro and Amazon Ergo 1.0** ran on Amazon Bedrock through `scripts/bedrock_bridge.py`.

## Three corrections to the AutomationBench start

The harness itself is unmodified and pinned. `scripts/start_automationbench.py` corrects three things at start, needed for local servers: the finish reason
"repetition" counts like "length" instead of being rolled again up to 40 times, the tokens of the last answer are counted, and an empty answer no longer causes a wait of up to 35 minutes.

## Deviations from the originals

- **LiveCodeBench:** only tasks that read from standard input, at most 12 test cases per task, 6 seconds each, slightly shortened prompt. Not comparable with the official leaderboard.
- **AA-Omniscience:** the judge was Claude Sonnet 5.5 instead of the model used by Artificial Analysis. Not comparable with their table.
- **MMLU-ProX and INCLUDE:** without example questions in the prompt.
- **AutomationBench:** the authors say that the public tasks are easier than the private ones and should not be compared with [their leaderboard](https://zapier.com/benchmarks).

## Statistics

- Intervals: Wilson, 95 %.
- Comparison of two models: exact McNemar test, two-sided, on the same tasks. It only looks at tasks where one model succeeds and the other fails.
  Several comparisons were made without a correction, so a p-value close to 0.05 would be weak evidence. None of the significant ones is close.
- Tokens per second in the main table: output tokens divided by model time, per request, during the 1.0.6 test. Minutes per task: median.

## Costs

- **Local:** (device price + setup) / five years + power, divided by the active hours. Base case: an assumed device price of 3,500 EUR (price level of mid 2026), 400 EUR for eight hours of setup,
  0.40 EUR per kWh, 100 W under load (an estimate, not measured at the plug), 45 W idle (ServeTheHome measured [42 to 47 W](https://www.servethehome.com/asus-ascent-gx10-review-a-new-nvidia-gb10-solution/4/)), six active hours per day.
  That is 0.45 EUR per active hour. Prices have risen since: in December 2026 the device started at 7,021 EUR. Your own numbers: `python3 scripts/costs.py 7021 6`.
- **Cloud:** tokens used times list price on 25 December 2026. Kimi ran on the Flex tier at half price. Claude ran on a subscription; the table shows the same tokens at API list prices.
- **Per solved run:** cost of the 150 runs of the five-trial test divided by the runs that passed.
- The idle time of a lightly used machine is included in the local price. With one active hour per day, the local price per run rises several times over.

## Limits

1. **30 tasks are few.** 20 of 30 means "somewhere between 49 and 81 %". Small differences between models are not proven.
2. **The five-trial test has a ceiling.** Opus 5.6 solves all 30 tasks, so the test cannot show how much further ahead it is.
3. **Public tasks may be in the training data** of any model.
4. **The judge of the knowledge test is a Claude model** and may favor its own family. Coding and German are checked without a language model.
5. **One machine, one point in time.** vLLM was a nightly build. Newer versions can change speed and quality.
6. **Quantized local models** were tested, not the original weights.
7. **Built with Claude Code.** The scripts were written and the runs were supervised with the help of Claude. The results can be recomputed from the per-task files.

"Abliterated" models are versions in which third parties removed the refusal behavior. They were measured to see whether that costs quality. Such files come from
private accounts and lack the safeguards of the original, so check them before use and do not expose them to others without protection of your own.

## What is published and what is not

Published: scripts, settings, task lists, prompts and one result row per task and model. Not published: raw transcripts and generated programs, because they contain the
benchmark tasks and would make contamination worse. The scripts are a cleaned and translated port of the ones that produced the results. The port was checked in three ways:
it reproduces every reported number from the per-task files, its coding grader gave the same verdict as the original on 120 stored answers of four models,
and the test runners were tried on a few tasks against live endpoints. A complete run with the port has not been done.
