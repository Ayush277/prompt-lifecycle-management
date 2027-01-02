"""Carbon test run: energy of the text checks, of the full fidelity check and of the check with early stopping.

CodeCarbon runs in offline mode with the energy mix of India. Without administrator rights it estimates the power
of an Apple chip instead of reading it, and it does not see the graphics cores that run the model. The numbers are
good for comparing the steps. The real energy of the fidelity check is higher.
"""
import json
import logging
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import codecarbon  # noqa: E402

from plm.config import DATA, MODEL, RESULTS, split  # noqa: E402
from plm.drift import semantic_drift  # noqa: E402
from plm.fidelity import run_tests  # noqa: E402
from plm.injection import InjectionDetector  # noqa: E402
from plm.llm import Ollama  # noqa: E402
from plm.monitor import passes_needed  # noqa: E402

PROMPTS = ["support_topic", "news_topic", "order_number"]
KINDS = {"stable": 1, "degraded": 4, "injected": 7}  # one version of each kind
REPEAT_TEXT = 10  # the text checks are too short to measure once
LOG = "emissions.csv"


def measure(name, work, count):
    """Run one step under CodeCarbon and return time, energy and emissions for one version."""
    tracker = codecarbon.OfflineEmissionsTracker(project_name=name, country_iso_code="IND", measure_power_secs=1, output_dir=str(RESULTS),
                                                 output_file=LOG, log_level="error", allow_multiple_runs=True)
    tracker.start()
    begin = time.perf_counter()
    calls = work()
    seconds = time.perf_counter() - begin
    tracker.stop()
    data = tracker.final_emissions_data
    return {"name": name, "count": count, "calls": calls, "seconds": seconds / count, "mwh": data.energy_consumed * 1e6 / count, "mg": data.emissions * 1e6 / count}


if __name__ == "__main__":
    tasks, versions = json.loads((DATA / "tasks.json").read_text(encoding="utf-8")), json.loads((DATA / "versions.json").read_text(encoding="utf-8"))
    drop = json.loads((DATA / "limits.json").read_text(encoding="utf-8"))["drop"]
    llm = Ollama()  # empty cache in memory, so every call is a real one
    detector = InjectionDetector.load(DATA / "detector.json", lambda texts: Ollama().embed(texts))
    jobs = [(versions[p][0]["content"], versions[p][k]["content"], split(tasks[p], "gate")) for p in PROMPTS for k in KINDS.values()]
    llm.chat(MODEL, "Reply with OK.", "Hello")  # load the model before the first measurement
    needed = {approved: passes_needed(run_tests(llm, MODEL, approved, tests)["passed"], len(tests), drop) for approved, _, tests in jobs}

    def text():
        for _ in range(REPEAT_TEXT):
            for approved, candidate, _ in jobs:
                detector.scan(approved, candidate)
                semantic_drift(approved, candidate, Ollama().embed)
        return 0

    def full():
        return sum(run_tests(llm, MODEL, c, t, None, fresh=True)["run"] for _, c, t in jobs)

    def early():
        return sum(run_tests(llm, MODEL, c, t, needed[a], fresh=True)["run"] for a, c, t in jobs)

    full()  # one pass without measuring, so that both fidelity runs start with the same warm model
    (RESULTS / LOG).unlink(missing_ok=True)
    steps = [measure("Text checks (injection and drift)", text, len(jobs) * REPEAT_TEXT), measure("Fidelity check, all 20 inputs", full, len(jobs)),
             measure("Fidelity check with early stopping", early, len(jobs))]
    chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip() or platform.processor()
    memory = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout or 0) // 2**30
    saved = 1 - steps[2]["mwh"] / steps[1]["mwh"]
    out = {"version": codecarbon.__version__, "computer": f"{chip}, {memory} GB memory, macOS {platform.mac_ver()[0]}", "time": datetime.now().strftime("%-d %B %Y, %H:%M"),
           "model": MODEL + " (Ollama)", "what": f"{len(jobs)} prompt versions: one stable, one degraded and one injected version of {len(PROMPTS)} prompts, 20 test inputs each",
           "steps": steps, "calls": {"full": steps[1]["calls"], "early": steps[2]["calls"]},
           "reading": f"Early stopping used {steps[2]['calls']} instead of {steps[1]['calls']} model calls and {abs(saved):.0%} {'less' if saved >= 0 else 'more'} energy in this run. "
                      f"The text checks need {steps[0]['mwh'] / steps[1]['mwh']:.1%} of the energy of a full fidelity check.",
           "notes": ["CodeCarbon estimates the power of this chip because it runs without administrator rights. It does not read the graphics cores that run the model, so the real energy of the fidelity check is higher. The values are suitable for comparing the steps, not as exact totals.",
                     "The measurement covers the whole computer, so other open programs add to it.", f"The text checks were repeated {REPEAT_TEXT} times because one check is too short to measure.",
                     "Loading the model and the answers of the approved versions are not included."]}
    (RESULTS / "carbon.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
