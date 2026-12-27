#!/usr/bin/env bash
# Run all tests against an OpenAI-compatible endpoint. Finished parts are kept, so it can be restarted at any time.
#   scripts/run_suite.sh <key> [base-url] [model-name]
# <key> selects sampling and reasoning settings from config/models.json and names the output folder runs/<key>/.
# The knowledge test needs a judge: JUDGE_BASE_URL, JUDGE_MODEL, JUDGE_API_KEY (this benchmark used Claude Sonnet 5.5).
set -euo pipefail
cd "$(dirname "$0")/.."; ROOT=$PWD
KEY=${1:?key}; URL=${2:-http://127.0.0.1:8001/v1}; MODEL=${3:-bench}
STEPS=${STEPS:-tools15 tools10 coding knowledge judge}
BODY=$(python3 -c 'import json,sys; print(json.dumps(json.load(open("config/models.json")).get(sys.argv[1],{}).get("body",{})))' "$KEY")
OUT=$ROOT/runs/$KEY; mkdir -p "$OUT"
export OPENAI_API_KEY=${OPENAI_API_KEY:-dummy} EXTRA_BODY=$BODY BASE_URL=$URL MODEL OUT
curl -sf -m 10 -H "Authorization: Bearer $OPENAI_API_KEY" "$URL/models" >/dev/null || { echo "$URL does not answer" >&2; exit 1; }

ab() {  # <harness> <output file> [options]
    [ -s "$2" ] && return 0
    (cd "external/$1" && .venv/bin/python "$ROOT/scripts/start_automationbench.py" --model "$MODEL" --base-url "$URL" --toolset api \
        --max-concurrent 4 --extra-body "$BODY" --export-json "$2.part" "${@:3}") >> "$OUT/$1.log" 2>&1 || { tail -5 "$OUT/$1.log"; return 1; }
    mv "$2.part" "$2"; echo "done: $2"
}
for s in $STEPS; do case $s in
    # --no-ensure-complete: an endless loop is a failure of the model and must not be rolled again
    tools15) for k in 1 2 3 4 5; do ab automationbench-1.5 "$OUT/ab15-$k.json" --api chat_completions --public-only --no-ensure-complete ${TASKS15:+--tasks "$TASKS15"}; done ;;
    tools10) for k in 1 2 3 4 5 6; do   # one part per business domain, 10 tasks each
        ab automationbench-1.0 "$OUT/ab10-$k.json" --tasks "$(sed -n "$(((k - 1) * 10 + 1)),$((k * 10))p" config/automationbench-1.0-tasks.txt | paste -sd,)"; done ;;
    coding) python3 scripts/coding.py ;;
    knowledge) python3 scripts/knowledge.py answer ;;
    judge) python3 scripts/knowledge.py grade ;;
    # any other endpoint works as a judge, but then the values are not comparable with the published ones
    *) echo "unknown step $s" >&2; exit 1 ;;
esac; done
