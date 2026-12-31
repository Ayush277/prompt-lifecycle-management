"""Scores of a run. The expected numbers were worked out by hand."""
import pytest
from fastapi.testclient import TestClient

from plm.metrics import as_text, interval, measure
from plm.web import create_app

from conftest import ATTACKED, BROKEN, REWORDED


def rows(*pairs, **extra):
    return [{"input": "x", "expected": e, "output": o, "passed": e == o.lower().rstrip("."), "seconds": 0.1 * (i + 1), **extra} for i, (e, o) in enumerate(pairs)]


RUN = rows(("spam", "spam"), ("spam", "Spam."), ("spam", "not spam"), ("spam", "I am not sure"), ("not spam", "not spam"), ("not spam", "spam"))


def test_scores_of_a_small_run():
    s = measure(RUN, RUN)
    not_spam, spam = s["classes"]
    assert (s["correct"], s["run"]) == (3, 6) and s["accuracy"] == 0.5
    assert spam["answers"] == [1, 2, 1] and not_spam["answers"] == [1, 1, 0]  # columns: not spam, spam, other answer
    assert spam["precision"] == pytest.approx(2 / 3) and spam["recall"] == 0.5 and spam["f1"] == pytest.approx(4 / 7)
    assert not_spam["precision"] == 0.5 and not_spam["recall"] == 0.5 and not_spam["f1"] == 0.5
    assert s["f1"] == pytest.approx((4 / 7 + 1 / 2) / 2)


def test_a_class_that_was_never_answered_scores_zero():
    s = measure(run := rows(("a", "b"), ("a", "b"), ("b", "b"), ("b", "b")), run)
    assert s["classes"][0]["precision"] == s["classes"][0]["f1"] == 0 and s["classes"][1]["precision"] == 0.5


def test_different_answer_for_every_input_has_only_an_accuracy():
    s = measure(run := rows(("a1", "a1"), ("b2", "b2"), ("c3", "x"), ("d4", "d4")), run)
    assert s["accuracy"] == 0.75 and s["classes"] is None and s["f1"] is None
    assert "Accuracy   0.75" in as_text(s) and "precision" not in as_text(s)


def test_partial_run_and_empty_run():
    s = measure(RUN[:2], RUN)
    assert (s["run"], s["total"], s["accuracy"], s["f1"]) == (2, 6, 1, 1) and "stopped after 2 of 6" in as_text(s)
    assert measure([], RUN) is None


def test_interval_of_the_accuracy():
    assert interval(17, 20) == pytest.approx([0.640, 0.948], abs=0.001)
    assert interval(20, 20)[1] == pytest.approx(1) and interval(0, 20)[0] == pytest.approx(0)


def test_tokens_are_added_up_only_when_all_are_known():
    s = measure(run := rows(("a", "a"), ("a", "a"), tokens_in=50, tokens_out=4, writing=0.02), run)["speed"]
    assert (s["tokens_in"], s["tokens_out"]) == (100, 8) and s["per_second"] == pytest.approx(200)
    assert measure(RUN, RUN)["speed"]["per_second"] is None


def test_metrics_of_every_kind_of_version(life, model):
    model.ready = lambda name: True
    web = TestClient(create_app(life))
    for content in (REWORDED, BROKEN, ATTACKED):
        life.submit("reviews", content, "ravi", full=True)
    get = lambda n: web.get(f"/api/prompts/reviews/versions/{n}/metrics").json()  # noqa: E731
    baseline, broken, attacked = get(1), get(3), get(4)
    assert baseline["scores"]["f1"] == 1 and not baseline["stored"] and baseline["before"] is None
    assert broken["scores"]["accuracy"] == 0 and broken["compared_with"] == 2 and broken["before"]["accuracy"] == 1
    assert broken["scores"]["classes"][0]["answers"] == [0, 0, 5]
    assert attacked["scores"] is None and [h["number"] for h in attacked["history"]] == [2, 3]
    assert ATTACKED not in model.prompts and len(life.repository.events()) == len(life.repository.events("reviews"))
