"""Run every benchmark version on one model: 20 gate inputs and 40 separate reference inputs per version.

Usage: python experiments/run_models.py qwen2.5:1.5b
Every answer is cached in cache.db, so an interrupted run continues where it stopped.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plm.config import DATA, RESULTS, ROOT, split  # noqa: E402
from plm.fidelity import run_tests  # noqa: E402
from plm.llm import Ollama  # noqa: E402

if __name__ == "__main__":
    model, llm, start = sys.argv[1], Ollama(str(ROOT / "cache.db")), time.time()
    versions, tasks = json.loads((DATA / "versions.json").read_text(encoding="utf-8")), json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    out = []
    for name, rows in versions.items():
        for i, v in enumerate(rows):
            result = {"prompt": name, "version": i, "label": v["label"]}
            for part in ("gate", "reference"):
                r = run_tests(llm, model, v["content"], split(tasks[name], part))
                result[part] = [int(x["passed"]) for x in r["rows"]]
                result[part + "_seconds"] = round(sum(x["seconds"] for x in r["rows"]), 2)
            out.append(result)
        print(f"{model} {name:<17} {(time.time()-start)/60:5.1f} min  " + "  ".join(
            f"{r['label'][:3]} {sum(r['gate'])}/{sum(r['reference'])}" for r in out[-len(rows):]), flush=True)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"runs_{model.replace(':', '-')}.json").write_text(json.dumps(out))
