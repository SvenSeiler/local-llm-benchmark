"""Starts the unmodified, pinned AutomationBench harness with three corrections, needed for local vLLM servers:

1. vLLM reports a stopped endless loop as finish_reason "repetition". The client does not know the value, raises an
   error and rolls the answer again up to 40 times. Here it counts like "length": the task ends and is graded.
2. The tokens of the last answer of each task were missing from the usage count.
3. The client treats an empty answer as a server problem and waits up to 35 minutes per task. A local server is not
   overloaded: same number of attempts, but without the pause. Real errors still wait.
"""
import re
import sys

import verifiers.clients.openai_chat_completions_client as vf_client
from automationbench import clients, runner

ORIG_POST = vf_client.post_chat_completion_with_routed_experts_sidecar
REASON = re.compile(rb'("finish_reason"\s*:\s*)"repetition"')


class _Client:
    """Passes post() through and only renames the unknown finish reason."""

    def __init__(self, client):
        self._client = client

    async def post(self, *args, **kwargs):
        response = await self._client.post(*args, **kwargs)
        # Quotes inside JSON strings are escaped, so model text can never match.
        new, n = REASON.subn(rb'\1"length"', response.content)
        if n:
            print("[LOOP] answer stopped by repetition_detection", file=sys.stderr, flush=True)
            response._content = new
        return response


async def post(client, path, **kwargs):
    return await ORIG_POST(_Client(client), path, **kwargs)


ORIG_RECORD = clients._record_model_call


def record(state, elapsed_s, native_response):
    ORIG_RECORD(state, elapsed_s, native_response)
    u = getattr(native_response, "usage", None)
    if isinstance(state, dict) and u is not None:
        total = state.setdefault("_usage", {"input_tokens": 0, "output_tokens": 0})
        total["input_tokens"] += u.prompt_tokens or 0
        total["output_tokens"] += u.completion_tokens or 0


def without_double_count(original):
    def extract(self, state):
        before = dict(state.get("_usage") or {})
        original(self, state)
        if before:
            state["_usage"] = before
    return extract


ORIG_DELAY = clients._retry_delay


def delay(attempt, *retry_after):
    # Only the branch for empty answers calls this without a second argument
    return ORIG_DELAY(attempt, *retry_after) if retry_after else 0.0


def install():
    clients._retry_delay = delay
    vf_client.post_chat_completion_with_routed_experts_sidecar = post
    clients._record_model_call = record
    classes = [k for k in vars(runner).values()
               if isinstance(k, type) and "_extract_usage_and_debug" in vars(k)]
    assert classes, "runner has changed"
    for k in classes:
        k._extract_usage_and_debug = without_double_count(k._extract_usage_and_debug)


if __name__ == "__main__":
    install()
    from automationbench.scripts.eval import main
    sys.exit(main())
