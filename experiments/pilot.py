"""Pilot: does every baseline prompt work on every model? Uses the 20 pilot inputs only, never the gate or reference inputs."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plm.config import DATA, ROOT, split  # noqa: E402
from plm.fidelity import run_tests  # noqa: E402
from plm.llm import Ollama  # noqa: E402

if __name__ == "__main__":
    llm = Ollama(str(ROOT / "cache.db"))
    prompts, tasks = json.loads((DATA / "prompts.json").read_text(encoding="utf-8")), json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    for model in sys.argv[1:] or ["qwen2.5:1.5b", "llama3.2:3b"]:
        for name in prompts:
            if name in tasks:
                r = run_tests(llm, model, prompts[name]["baseline"], split(tasks[name], "pilot"))
                wrong = [(x["expected"], x["output"][:50]) for x in r["rows"] if not x["passed"]][:4]
                print(f"{model:<14} {name:<17} {r['passed']:>2}/20  {sum(x['seconds'] for x in r['rows'])/20:.2f}s  {wrong}", flush=True)
