#!/usr/bin/env bash
# Start one model in vLLM on the GB10 with the exact flags used in the benchmark (config/models.json).
#   scripts/serve.sh glimmer15 [context, default 98304]      weights are expected in $MODELS_DIR/<repo>
#
# WARNING: CPU and GPU share one memory pool on this machine. If vLLM plus everything else exceeds it, the whole
# system can freeze, not just the container. Stop other models first and watch `free -g` while the model loads.
set -euo pipefail
cd "$(dirname "$0")/.."
KEY=${1:?model key from config/models.json}; CTX=${2:-98304}; MODELS_DIR=${MODELS_DIR:-$HOME/models}
mapfile -d '' -t A < <(python3 - "$KEY" <<'P'
import json, sys
m = json.load(open("config/models.json"))[sys.argv[1]]
if m.get("cloud"):
    sys.exit("cloud models are not served locally")
print(m["image"], m["repo"], str(m["gpu_memory_utilization"]), *m["flags"], sep="\0", end="\0")
P
)
[ ${#A[@]} -gt 3 ] || exit 1
[ -d "$MODELS_DIR/${A[1]}" ] || { echo "missing: $MODELS_DIR/${A[1]}  (hf download ${A[1]} --revision ... , see config/models.json)" >&2; exit 1; }
docker run -d --name llm-bench --gpus all --network host -v "$MODELS_DIR:/models" "${A[0]}" --model "/models/${A[1]}" \
    --served-model-name bench --host 127.0.0.1 --port 8001 --tensor-parallel-size 1 --trust-remote-code --moe-backend auto \
    --gpu-memory-utilization "${A[2]}" --max-model-len "$CTX" --max-num-seqs 8 --max-num-batched-tokens 8192 \
    --enable-chunked-prefill --enable-prefix-caching --enable-auto-tool-choice "${A[@]:3}"
echo "loading, ready when this answers: curl http://127.0.0.1:8001/v1/models"
