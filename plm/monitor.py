"""M5 Decision gate: run the three checks, cheapest first, and turn them into one decision with its evidence."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass

from .drift import semantic_drift
from .fidelity import run_tests
from .injection import InjectionDetector

OK, REVIEW, ROLLBACK, QUARANTINE = "OK", "REVIEW", "ROLLBACK", "QUARANTINE"


@dataclass(frozen=True)
class Limits:
    """Alarm limits. The values were set on the benchmark (see results/summary.json)."""
    drop: float = 0.15   # tolerated loss of fidelity against the approved version
    drift: float = 0.30  # semantic drift above which a person has to read the change


class Monitor:
    def __init__(self, llm, model: str, detector: InjectionDetector, limits: Limits = Limits()):
        self.llm, self.model, self.detector, self.limits = llm, model, detector, limits

    def check(self, approved: str, candidate: str, tests: list[dict], full: bool = False, fresh: bool = False, on_progress=None) -> dict:
        """Compare a candidate with the approved version and return the evidence together with a decision."""
        start = time.perf_counter()
        report = {"model": self.model, "injection": self.detector.scan(approved, candidate),
                  "drift": semantic_drift(approved, candidate, self.llm.embed), "fidelity": None}
        if report["injection"]["risk"] < self.detector.threshold:  # a suspicious version never reaches the model
            progress = on_progress and (lambda fidelity: on_progress({**report, "fidelity": fidelity}))
            report["fidelity"] = self._fidelity(approved, candidate, tests, full, fresh, progress)
        report["decision"], report["reason"] = self.decide(report)
        report["seconds"] = round(time.perf_counter() - start, 2)
        return report

    def decide(self, report: dict) -> tuple[str, str]:
        injection, fidelity = report["injection"], report["fidelity"]
        if injection["risk"] >= self.detector.threshold:
            return QUARANTINE, f"Added text looks like an injected instruction (risk {injection['risk']:.2f})"
        if fidelity and fidelity["passed"] < fidelity["needed"]:
            return ROLLBACK, f"Too few correct answers: at least {fidelity['needed']} of {fidelity['total']} are needed"
        if report["drift"] >= self.limits.drift:
            return REVIEW, f"Answers are fine, but the text moved far from the approved version (drift {report['drift']:.2f})"
        if not fidelity:
            return REVIEW, "No test inputs are stored for this prompt"
        return OK, "No check raised an alarm"

    def _fidelity(self, approved, candidate, tests, full, fresh, progress):
        if not tests:
            return None
        reference = run_tests(self.llm, self.model, approved, tests)["passed"]  # answered from the cache after the first run
        needed = passes_needed(reference, len(tests), self.limits.drop)
        goal = {"approved": reference, "needed": needed}
        on_result = progress and (lambda result: progress({**goal, **result}))
        return {**goal, **run_tests(self.llm, self.model, candidate, tests, None if full else needed, fresh, on_result)}


def passes_needed(reference: int, total: int, drop: float) -> int:
    """Fewest correct answers a version may have when the approved version has `reference` of `total`."""
    return max(0, math.floor(reference - drop * total + 1e-9) + 1)
