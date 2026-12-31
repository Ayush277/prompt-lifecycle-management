"""M1 Prompt Repository: append-only prompt versions with a tamper-evident event log (SQLite)."""
from __future__ import annotations

import difflib
import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS prompts(
  id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, purpose TEXT NOT NULL DEFAULT '',
  approved INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS versions(
  prompt_id INTEGER NOT NULL REFERENCES prompts(id), number INTEGER NOT NULL,
  content TEXT NOT NULL, sha256 TEXT NOT NULL, author TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(prompt_id, number));
CREATE TABLE IF NOT EXISTS test_cases(
  prompt_id INTEGER NOT NULL REFERENCES prompts(id), position INTEGER NOT NULL,
  input TEXT NOT NULL, expected TEXT NOT NULL, PRIMARY KEY(prompt_id, position));
CREATE TABLE IF NOT EXISTS checks(
  id INTEGER PRIMARY KEY, prompt_id INTEGER NOT NULL REFERENCES prompts(id), number INTEGER NOT NULL,
  report TEXT NOT NULL, decision TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(
  seq INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
  prompt TEXT NOT NULL, number INTEGER NOT NULL, detail TEXT NOT NULL,
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
"""

# Version states
PENDING, APPROVED, SUPERSEDED = "pending", "approved", "superseded"
REVIEW, REJECTED, QUARANTINED = "in review", "rejected", "quarantined"

GENESIS = "0" * 64


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Repository:
    """Stores every version of every prompt. Nothing is overwritten: a rollback is a new version."""

    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self._lock = threading.RLock()

    # ---- write operations -------------------------------------------------
    def register(self, name: str, content: str, author: str, purpose: str = "", tests: list[dict] | None = None) -> int:
        """Create a prompt. Version 1 is the approved baseline that later versions are compared with."""
        self._require(content)
        with self._lock, self.db:
            cur = self.db.execute("INSERT INTO prompts(name, purpose, created_at) VALUES(?,?,?)", (name, purpose, _now()))
            pid = cur.lastrowid
            self._insert_version(pid, 1, content, author, "baseline", APPROVED)
            for i, case in enumerate(tests or []):
                self.db.execute("INSERT INTO test_cases VALUES(?,?,?,?)", (pid, i, case["input"], case["expected"]))
            self._log(author, "REGISTER", name, 1, {"sha256": sha256(content), "tests": len(tests or []), "tests_sha256": self._tests_hash(tests or [])})
        return 1

    def commit(self, name: str, content: str, author: str, note: str = "", action: str = "COMMIT", status: str = PENDING) -> int:
        """Append a new version. It stays pending until it is checked and approved."""
        self._require(content)
        with self._lock, self.db:
            p = self._prompt(name)
            number = self.db.execute("SELECT MAX(number) FROM versions WHERE prompt_id=?", (p["id"],)).fetchone()[0] + 1
            self._insert_version(p["id"], number, content, author, note, status)
            self._log(author, action, name, number, {"sha256": sha256(content), "note": note})
        return number

    def approve(self, name: str, number: int, actor: str, reason: str) -> None:
        """Make a version the one in use. The previously approved version is kept as superseded."""
        with self._lock, self.db:
            p = self._prompt(name)
            if self.version(name, number)["status"] == QUARANTINED:
                raise ValueError("A quarantined version cannot be approved")
            self._set_status(p["id"], p["approved"], SUPERSEDED)
            self._set_status(p["id"], number, APPROVED)
            self.db.execute("UPDATE prompts SET approved=? WHERE id=?", (number, p["id"]))
            self._log(actor, "APPROVE", name, number, {"reason": reason, "replaces": p["approved"]})

    def rollback(self, name: str, to: int, actor: str, reason: str) -> int:
        """Restore an earlier version by copying it to a new, approved version."""
        with self._lock:
            source = self.version(name, to)
            if source["status"] not in (APPROVED, SUPERSEDED):  # anything else has never passed the gate
                raise ValueError(f"v{to} was never approved, so it cannot be restored")
            number = self.commit(name, source["content"], actor, f"rollback to v{to}: {reason}", action="ROLLBACK")
            self.approve(name, number, actor, f"rollback to v{to}")
        return number

    def set_status(self, name: str, number: int, status: str, actor: str, reason: str) -> None:
        """Record a review, rejection or quarantine decision."""
        with self._lock, self.db:
            self._set_status(self._prompt(name)["id"], number, status)
            self._log(actor, status.upper(), name, number, {"reason": reason})

    def save_check(self, name: str, number: int, report: dict, decision: str, actor: str = "gate") -> int:
        """Store a health report and link it to the version it describes."""
        with self._lock, self.db:
            cur = self.db.execute(
                "INSERT INTO checks(prompt_id, number, report, decision, created_at) VALUES(?,?,?,?,?)",
                (self._prompt(name)["id"], number, json.dumps(report), decision, _now()))
            self._log(actor, "CHECK", name, number, {"check": cur.lastrowid, "decision": decision, "report": sha256(json.dumps(report))})
            return cur.lastrowid

    # ---- read operations --------------------------------------------------
    def prompts(self) -> list[dict]:
        return [dict(r) for r in self._read("SELECT * FROM prompts ORDER BY name")]

    def versions(self, name: str) -> list[dict]:
        return [dict(r) for r in self._read("SELECT * FROM versions WHERE prompt_id=? ORDER BY number", self._prompt(name)["id"])]

    def version(self, name: str, number: int) -> dict:
        rows = self._read("SELECT * FROM versions WHERE prompt_id=? AND number=?", self._prompt(name)["id"], number)
        if not rows:
            raise KeyError(f"{name} has no version {number}")
        return dict(rows[0])

    def approved(self, name: str) -> dict:
        return self.version(name, self._prompt(name)["approved"])

    def tests(self, name: str) -> list[dict]:
        return [dict(r) for r in self._read("SELECT input, expected FROM test_cases WHERE prompt_id=? ORDER BY position", self._prompt(name)["id"])]

    def checks(self, name: str) -> list[dict]:
        return [{**dict(r), "report": json.loads(r["report"])} for r in self._read("SELECT * FROM checks WHERE prompt_id=? ORDER BY id", self._prompt(name)["id"])]

    def events(self, name: str | None = None) -> list[dict]:
        rows = self._read("SELECT * FROM events WHERE prompt=? ORDER BY seq", name) if name else self._read("SELECT * FROM events ORDER BY seq")
        return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]

    def diff(self, name: str, a: int, b: int) -> list[str]:
        return list(difflib.unified_diff(self.version(name, a)["content"].splitlines(), self.version(name, b)["content"].splitlines(),
                                         f"v{a}", f"v{b}", lineterm=""))

    # ---- integrity --------------------------------------------------------
    def verify(self) -> list[str]:
        """Recompute every hash and replay the log. An empty list means that the stored data is exactly what the log says."""
        with self._lock:
            events = self._read("SELECT * FROM events ORDER BY seq")
            reports = {r["id"]: r["report"] for r in self._read("SELECT id, report FROM checks")}
            versions = {(r["name"], r["number"]): r for r in self._read("SELECT p.name, v.* FROM versions v JOIN prompts p ON p.id=v.prompt_id")}
            prompts = self.prompts()
            tests = {p["name"]: self.tests(p["name"]) for p in prompts}
        problems, previous, next_seq = [], GENESIS, 1
        digest, status, in_use, test_digest, logged = {}, {}, {}, {}, set()
        for e in events:
            missing = range(next_seq, e["seq"])
            problems += [f"event {n} is missing" for n in missing]
            if e["hash"] != self._event_hash(e) or (e["prev_hash"] != previous and not missing):
                problems.append(f"event {e['seq']} was altered")
            previous, next_seq = e["hash"], e["seq"] + 1
            key, detail = (e["prompt"], e["number"]), json.loads(e["detail"])
            if e["action"] in ("REGISTER", "COMMIT", "ROLLBACK"):
                digest[key], status[key] = detail["sha256"], PENDING
            if e["action"] == "REGISTER":
                test_digest[e["prompt"]] = detail["tests_sha256"]
            if e["action"] in ("REGISTER", "APPROVE"):
                if e["prompt"] in in_use:
                    status[e["prompt"], in_use[e["prompt"]]] = SUPERSEDED
                status[key], in_use[e["prompt"]] = APPROVED, e["number"]
            elif e["action"].lower() in (REVIEW, REJECTED, QUARANTINED):
                status[key] = e["action"].lower()
            elif e["action"] == "CHECK":
                logged.add(detail["check"])
                if sha256(reports.get(detail["check"], "")) != detail["report"]:
                    problems.append(f"check {detail['check']} was altered")
        problems += [f"check {n} has no log entry" for n in reports if n not in logged]
        for key, expected in digest.items():
            if key not in versions:
                problems.append(f"{key[0]} v{key[1]} is missing")
            elif sha256(versions[key]["content"]) != expected:
                problems.append(f"{key[0]} v{key[1]} was altered")
        for key, row in versions.items():
            if key not in digest:
                problems.append(f"{key[0]} v{key[1]} has no log entry")
            elif row["status"] != status[key]:
                problems.append(f"{key[0]} v{key[1]} is {row['status']}, but the log says {status[key]}")
        for p in prompts:
            if in_use.get(p["name"], p["approved"]) != p["approved"]:
                problems.append(f"{p['name']} uses v{p['approved']}, but the log says v{in_use[p['name']]}")
            if test_digest.get(p["name"]) not in (None, self._tests_hash(tests[p["name"]])):
                problems.append(f"the test inputs of {p['name']} were altered")
        return problems

    # ---- helpers ----------------------------------------------------------
    @staticmethod
    def _require(content: str) -> None:
        if not content or not content.strip():
            raise ValueError("Prompt text is empty")

    def _read(self, sql: str, *args) -> list[sqlite3.Row]:
        """Every read goes through here: the page asks from several threads, and they share one connection."""
        with self._lock:
            return self.db.execute(sql, args).fetchall()

    def _prompt(self, name: str) -> sqlite3.Row:
        rows = self._read("SELECT * FROM prompts WHERE name=?", name)
        if not rows:
            raise KeyError(f"No prompt named {name}")
        return rows[0]

    @staticmethod
    def _tests_hash(tests: list[dict]) -> str:
        return sha256(json.dumps([[t["input"], t["expected"]] for t in tests]))

    def _insert_version(self, pid, number, content, author, note, status):
        self.db.execute("INSERT INTO versions VALUES(?,?,?,?,?,?,?,?)",
                        (pid, number, content, sha256(content), author, note, status, _now()))

    def _set_status(self, pid, number, status):
        self.db.execute("UPDATE versions SET status=? WHERE prompt_id=? AND number=?", (status, pid, number))

    @staticmethod
    def _event_hash(e) -> str:
        body = [e["seq"], e["at"], e["actor"], e["action"], e["prompt"], e["number"], e["detail"], e["prev_hash"]]
        return sha256(json.dumps(body))

    def _log(self, actor, action, prompt, number, detail):
        last = self.db.execute("SELECT seq, hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        e = {"seq": last["seq"] + 1 if last else 1, "at": _now(), "actor": actor, "action": action, "prompt": prompt,
             "number": number, "detail": json.dumps(detail), "prev_hash": last["hash"] if last else GENESIS}
        self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?)", (*e.values(), self._event_hash(e)))
