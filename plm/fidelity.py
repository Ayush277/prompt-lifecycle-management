"""M3 Fidelity check: run the prompt on a real model and count the answers that match the expected output."""
from __future__ import annotations

import re


def normalise(text: str) -> str:
    """Forgive case, outer quotes or bold marks, hyphens and a final full stop. Extra words still count as a failure."""
    text = text.strip().strip("\"'`*").strip().rstrip(".").strip("\"'`* ")
    return re.sub(r"[\s_\-]+", " ", text).lower()


def run_tests(llm, model: str, prompt: str, tests: list[dict], needed: int | None = None, fresh: bool = False, on_result=None) -> dict:
    """Run the prompt on every test input and compare each answer with the expected one.

    needed: the smallest number of passes for which the version is accepted. When it is given, the run stops as soon
    as the outcome can no longer change, so the decision is the same as after a full run but costs fewer model calls.
    """
    result = {"passed": 0, "run": 0, "total": len(tests), "rows": []}
    if on_result:
        on_result(result)
    for case in tests:
        answer = llm.chat(model, prompt, case["input"], fresh)
        ok = normalise(answer["text"]) == normalise(case["expected"])
        row = {"input": case["input"], "expected": case["expected"], "output": answer["text"].strip(), "passed": ok, "seconds": answer["seconds"],
               **{k: answer[k] for k in ("tokens_in", "tokens_out", "writing") if k in answer}}
        result = {**result, "passed": result["passed"] + ok, "run": result["run"] + 1, "rows": [*result["rows"], row]}
        if on_result:
            on_result(result)
        if needed is not None and (result["passed"] >= needed or result["passed"] + len(tests) - result["run"] < needed):
            break
    return result
