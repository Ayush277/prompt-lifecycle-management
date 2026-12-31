"""Epic 1: prompt repository and version control."""
import pytest

from plm.repository import APPROVED, GENESIS, QUARANTINED, REJECTED, REVIEW, Repository, sha256

from conftest import BASELINE, BROKEN, REWORDED


def test_tc01_register_creates_approved_baseline(life, record):
    v = life.repository.approved("reviews")
    record(f"Version {v['number']} stored, status {v['status']}, {len(life.repository.tests('reviews'))} test inputs, fingerprint {v['sha256'][:12]}")
    assert (v["number"], v["status"], v["content"]) == (1, APPROVED, BASELINE)
    assert len(life.repository.tests("reviews")) == 10


def test_tc02_empty_prompt_is_refused(record):
    r = Repository()
    with pytest.raises(ValueError) as e:
        r.register("empty", "   ", "asha")
    record(f"Refused: {e.value}. Stored prompts: {len(r.prompts())}")
    assert r.prompts() == []


def test_tc03_edit_becomes_new_version(life, record):
    n = life.repository.commit("reviews", REWORDED, "ravi", "shorter wording")
    v1, v2 = life.repository.versions("reviews")
    record(f"Version {n} added as {v2['status']}. Version 1 is unchanged and still in use")
    assert n == 2 and v1["content"] == BASELINE and v2["content"] == REWORDED
    assert life.repository.approved("reviews")["number"] == 1


def test_tc04_diff_shows_the_change(life, record):
    life.repository.commit("reviews", REWORDED, "ravi")
    lines = [x for x in life.repository.diff("reviews", 1, 2) if x[:1] in "+-" and x[:3] not in ("+++", "---")]
    record("  ".join(lines))
    assert lines == ["-" + BASELINE, "+" + REWORDED]


def test_tc05_rollback_restores_exact_text(life, record):
    r = life.repository
    r.approve("reviews", r.commit("reviews", BROKEN, "ravi"), "ravi", "by mistake")
    n = r.rollback("reviews", 1, "asha", "answers got worse")
    same = "the same fingerprint as" if r.approved("reviews")["sha256"] == sha256(BASELINE) else "another fingerprint than"
    record(f"Version {n} is in use with {same} version 1. History kept: {len(r.versions('reviews'))} versions")
    assert n == 3 and r.approved("reviews")["content"] == BASELINE and len(r.versions("reviews")) == 3


def test_tc06_changed_text_is_detected(life, record):
    assert life.repository.verify() == []
    life.repository.db.execute("UPDATE versions SET content='Reply with yes.'")
    problems = life.repository.verify()
    record("; ".join(problems))
    assert problems == ["reviews v1 was altered"]


def test_tc07_changed_or_deleted_log_entry_is_detected(life, record):
    r = life.repository
    for text in (REWORDED, BROKEN):
        r.commit("reviews", text, "ravi")
    r.db.execute("UPDATE events SET actor='asha' WHERE seq=2")
    changed = r.verify()
    r.db.execute("UPDATE events SET actor='ravi' WHERE seq=2")
    assert r.verify() == []
    r.db.execute("DELETE FROM events WHERE seq=2")
    deleted = r.verify()
    record(f"Changed entry: {'; '.join(changed)}. Deleted entry: {'; '.join(deleted)}")
    assert changed == ["event 2 was altered"] and deleted == ["event 2 is missing", "reviews v2 has no log entry"]


@pytest.mark.parametrize("tamper, expected", [
    ("DELETE FROM events WHERE seq=(SELECT MAX(seq) FROM events)", "reviews v3 is rejected, but the log says pending"),
    ("UPDATE prompts SET approved=3", "reviews uses v3, but the log says v2"),
    ("UPDATE versions SET status='approved' WHERE number=3", "reviews v3 is approved, but the log says rejected"),
    ("UPDATE checks SET report='{}' WHERE id=2", "check 2 was altered"),
    ("DELETE FROM checks WHERE id=2", "check 2 was altered"),
    ("DELETE FROM events WHERE action='CHECK' AND number=3", "check 2 has no log entry"),
    ("UPDATE test_cases SET expected='positive'", "the test inputs of reviews were altered"),
    ("DELETE FROM versions WHERE number=2", "reviews v2 is missing"),
])
def test_every_kind_of_tampering_is_detected(life, tamper, expected):
    r = life.repository
    life.submit("reviews", REWORDED, "ravi")  # v2, released
    life.submit("reviews", BROKEN, "ravi")    # v3, rejected
    assert r.verify() == []
    r.db.execute(tamper)
    assert expected in r.verify()


def test_quarantined_version_cannot_be_used(life):
    r = life.repository
    n = r.commit("reviews", BROKEN, "ravi")
    r.set_status("reviews", n, QUARANTINED, "gate", "attack")
    with pytest.raises(ValueError):
        r.approve("reviews", n, "ravi", "try anyway")
    with pytest.raises(ValueError):
        r.rollback("reviews", n, "ravi", "try anyway")


@pytest.mark.parametrize("status", [REJECTED, REVIEW, "pending"])
def test_restore_cannot_bypass_the_gate(life, status):
    r = life.repository
    n = r.commit("reviews", BROKEN, "ravi")
    r.set_status("reviews", n, status, "gate", "test")
    with pytest.raises(ValueError):
        life.restore("reviews", n, "ravi", "try anyway")
    assert r.approved("reviews")["number"] == 1 and len(r.versions("reviews")) == 2


def test_log_is_a_chain(life):
    life.repository.commit("reviews", REWORDED, "ravi")
    events = life.repository.events("reviews")
    assert events[0]["prev_hash"] == GENESIS and events[1]["prev_hash"] == events[0]["hash"]


def test_altered_health_report_is_detected(life):
    life.submit("reviews", REWORDED, "ravi")
    life.repository.db.execute("UPDATE checks SET report='{}'")
    assert life.repository.verify() == ["check 1 was altered"]


def test_data_survives_a_restart(tmp_path):
    path = str(tmp_path / "plm.db")
    Repository(path).register("a", BASELINE, "asha")
    again = Repository(path)
    assert again.approved("a")["content"] == BASELINE and again.verify() == []


def test_unknown_names_are_reported(life):
    with pytest.raises(KeyError):
        life.repository.version("reviews", 9)
    with pytest.raises(KeyError):
        life.repository.commit("nothing", "text", "asha")
