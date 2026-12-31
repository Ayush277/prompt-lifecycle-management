"""Lifecycle service: the operations used by the command line and the web page."""
from __future__ import annotations

import threading

from . import repository as repo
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
