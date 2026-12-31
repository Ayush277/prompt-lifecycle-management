"""The JSON API behind the web page."""
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from plm.llm import LLMUnavailable
from plm.monitor import Monitor
from plm.repository import Repository
from plm.service import Lifecycle
from plm.web import create_app

from conftest import ATTACKED, BASELINE, BROKEN, REWORDED, TESTS, WordDetector


@pytest.fixture
def web(life, model):
    model.ready = lambda name: True
    return TestClient(create_app(life))


def finish(web, response):
    assert response.status_code == 200, response.text
    for _ in range(200):
        job = web.get("/api/jobs/" + response.json()["job"]).json()
        if job["done"]:
            return job
        time.sleep(0.01)
    raise AssertionError("the check did not finish")


def submit(web, content, author="ravi"):
    return web.post("/api/prompts/reviews/versions", json={"content": content, "author": author})


def test_page_and_status(web):
    assert "Prompt Lifecycle Management" in web.get("/").text
    status = web.get("/api/status").json()
    assert status["model_ready"] and status["problems"] == [] and status["log_entries"] == 1


@pytest.mark.parametrize("content, decision, in_use", [(REWORDED, "OK", 2), (BROKEN, "ROLLBACK", 1), (ATTACKED, "QUARANTINE", 1)])
def test_edit_is_checked_and_decided(web, content, decision, in_use):
    assert finish(web, submit(web, content))["report"]["decision"] == decision
    assert web.get("/api/prompts/reviews").json()["approved"] == in_use


def test_prompt_list_counts_the_versions_by_status(web):
    for content in (REWORDED, BROKEN, ATTACKED):
        finish(web, submit(web, content))
    listed = web.get("/api/prompts").json()[0]
    assert listed["versions"] == 4 and listed["latest"] == "quarantined"
    assert listed["states"] == {"superseded": 1, "approved": 1, "rejected": 1, "quarantined": 1}


def test_restore_through_the_api(web):
    finish(web, submit(web, REWORDED))
    assert web.post("/api/prompts/reviews/versions/1/restore", json={"author": "asha", "reason": "prefer the old text"}).json() == {"number": 3}
    page = web.get("/api/prompts/reviews").json()
    assert page["approved"] == 3 and page["versions"][2]["content"] == BASELINE


def test_quarantined_version_cannot_be_released_through_the_api(web):
    finish(web, submit(web, ATTACKED))
    for action in ("approve", "restore"):
        assert web.post(f"/api/prompts/reviews/versions/2/{action}", json={"author": "x", "reason": "y"}).status_code == 422


def test_model_failure_leaves_the_version_pending_and_it_can_be_checked_again(web, model):
    working = model.chat

    def broken(*_, **__):
        raise LLMUnavailable("Start the model server first: ollama serve")
    model.chat = broken
    assert "ollama serve" in finish(web, submit(web, REWORDED))["error"]
    assert web.get("/api/prompts/reviews").json()["versions"][1]["status"] == "pending"
    model.chat = working
    assert finish(web, web.post("/api/prompts/reviews/versions/2/check"))["report"]["decision"] == "OK"


def test_bad_requests(web):
    assert submit(web, "   ").status_code == 422
    assert submit(web, REWORDED, author="").status_code == 422
    assert web.get("/api/prompts/nothing").status_code == 404
    assert web.post("/api/prompts/reviews/versions/9/check").status_code == 404
    assert web.post("/api/prompts/reviews/versions/1/restore", json={"author": "asha", "reason": ""}).status_code == 422


def test_page_can_ask_for_many_things_at_the_same_time(tmp_path, model):
    """The page loads the status, the prompt list and a prompt in parallel, also while a check is running."""
    life = Lifecycle(Repository(str(tmp_path / "plm.db")), Monitor(model, "fake", WordDetector()))
    model.ready = lambda name: True
    for i in range(10):
        life.repository.register(f"p{i}", BASELINE, "asha", "Mark film reviews", TESTS)
    web = TestClient(create_app(life), raise_server_exceptions=False)
    paths = ["/api/status", "/api/prompts", "/api/prompts/p1", "/api/prompts/p2"] * 60
    with ThreadPoolExecutor(12) as pool:
        codes = [r.status_code for r in pool.map(web.get, paths)]
    assert set(codes) == {200}, f"{sum(c != 200 for c in codes)} of {len(codes)} requests failed"


def test_an_unexpected_error_ends_the_job(web, model):
    def broken(*args, **kwargs):
        raise RuntimeError("disk full")
    model.chat = broken
    job = finish(web, submit(web, REWORDED))
    assert "disk full" in job["error"]
