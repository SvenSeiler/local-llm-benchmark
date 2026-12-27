# Third-party material

The code in this repository is under the [MIT License](LICENSE). My own texts, charts and result files are under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The following material belongs to others and keeps its own license.

| Material | In this repository | Source and version | License |
|---|---|---|---|
| AutomationBench 1.5.0.1 and 1.0.6 (Zapier) | no, `scripts/setup.sh` clones it; only 60 task names in `config/` | [zapier/AutomationBench](https://github.com/zapier/AutomationBench), commits `e1d85be` and `4a8e106` | MIT |
| LiveCodeBench, code_generation_lite | no, `scripts/setup.sh` downloads it; only 30 question ids in `config/` | [livecodebench/code_generation_lite](https://huggingface.co/datasets/livecodebench/code_generation_lite), `test6.jsonl` | tasks belong to the contest sites |
| AA-Omniscience-Public v1.1 (Artificial Analysis) | yes, unchanged: `data/omniscience.csv` and the two prompts | [dataset](https://huggingface.co/datasets/ArtificialAnalysis/AA-Omniscience-Public-v1.1), revision `1f9cbce` | Apache 2.0 |
| MMLU-ProX, German | yes, 200 questions in `data/german.jsonl`, reformatted | [li-lab/MMLU-ProX-Lite](https://huggingface.co/datasets/li-lab/MMLU-ProX-Lite), revision `e82aafb` | MIT, as stated for [MMLU-ProX](https://huggingface.co/datasets/li-lab/MMLU-ProX) |
| INCLUDE-base-44, German (Cohere Labs) | yes, all 139 questions in `data/german.jsonl`, reformatted | [CohereLabs/include-base-44](https://huggingface.co/datasets/CohereLabs/include-base-44), revision `d2e1f60` | Apache 2.0 |

"Reformatted" means: one JSON object per line with uniform field names. Questions, options and answers are unchanged.
Apache License 2.0: <https://www.apache.org/licenses/LICENSE-2.0>.

Model names and trademarks belong to their owners. This project is not affiliated with any of the companies named here.
Model licenses are listed in [RESULTS.md](RESULTS.md). Read them before you use a model commercially.
