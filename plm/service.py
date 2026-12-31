"""Lifecycle service: the operations used by the command line and the web page."""
from __future__ import annotations

import threading

from . import repository as repo
from .fidelity import run_tests
from .metrics import measure
from .monitor import OK, QUARANTINE, REVIEW, ROLLBACK, Monitor
from .repository import Repository

STATUS_AFTER = {REVIEW: repo.REVIEW, ROLLBACK: repo.REJECTED, QUARANTINE: repo.QUARANTINED}


class Lifecycle:
    def __init__(self, repository: Repository, monitor: Monitor):
        self.repository, self.monitor = repository, monitor
        self._one_check = threading.Lock()

    def submit(self, name: str, content: str, author: str, note: str = "", **options) -> dict:
        """Commit a new version, check it and act on the decision."""
        number = self.repository.commit(name, content, author, note)
        return {"number": number, **self.check(name, number, **options)}

    def check(self, name: str, number: int, **options) -> dict:
        """Check a pending version against the approved one. Only an OK version replaces the version in use."""
        with self._one_check:  # one at a time, so that every version is compared with the latest approved one
            approved, candidate = self.repository.approved(name), self.repository.version(name, number)
            if candidate["status"] != repo.PENDING:
                raise ValueError(f"v{number} was already checked")
            report = self.monitor.check(approved["content"], candidate["content"], self.repository.tests(name), **options)
            report["compared_with"] = approved["number"]
            self.repository.save_check(name, number, report, report["decision"])
            if report["decision"] == OK:
                self.repository.approve(name, number, "gate", report["reason"])
            else:
                self.repository.set_status(name, number, STATUS_AFTER[report["decision"]], "gate", report["reason"])
        return report

    def metrics(self, name: str, number: int) -> dict:
        """Scores of one version, of the version it was compared with, and of every other version with stored answers."""
        checks = {c["number"]: c["report"] for c in self.repository.checks(name)}
        history = [{"number": n, "decision": r["decision"], **measure(r["fidelity"]["rows"], self.repository.tests(name))}
                   for n, r in checks.items() if (r["fidelity"] or {}).get("rows")]
        before = checks.get(number, {}).get("compared_with")
        return {"number": number, "model": checks.get(number, {}).get("model", self.monitor.model), "stored": number in checks,
                "scores": self.evaluate(name, number), "compared_with": before, "before": before and self.evaluate(name, before), "history": history}

    def evaluate(self, name: str, number: int, fresh: bool = False, on_result=None) -> dict | None:
        """Scores from the stored check. A version in use without a check, such as the baseline, is run on the test inputs.

        Returns None for a version that was never sent to the model. Nothing is written to the log.
        """
        version, tests = self.repository.version(name, number), self.repository.tests(name)
        report = next((c["report"] for c in reversed(self.repository.checks(name)) if c["number"] == number), None)
        if version["status"] in (repo.PENDING, repo.QUARANTINED) or not tests:
            return None
        if report and report["fidelity"] and not fresh:
            return measure(report["fidelity"]["rows"], tests)
        return measure(run_tests(self.monitor.llm, self.monitor.model, version["content"], tests, fresh=fresh, on_result=on_result)["rows"], tests)

    def review(self, name: str, number: int, accept: bool, actor: str, reason: str) -> None:
        """A person decides about a version that the gate sent to review."""
        if self.repository.version(name, number)["status"] != repo.REVIEW:
            raise ValueError(f"v{number} is not waiting for a review")
        if accept:
            self.repository.approve(name, number, actor, reason)
        else:
            self.repository.set_status(name, number, repo.REJECTED, actor, reason)

    def restore(self, name: str, number: int, actor: str, reason: str) -> int:
        """Bring an earlier approved version back into use. Returns the number of the new version."""
        return self.repository.rollback(name, number, actor, reason)
