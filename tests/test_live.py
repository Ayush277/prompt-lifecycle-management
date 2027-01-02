"""Live tests: the real page service, the real classifier and the real local model. Skipped when the model server is off."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from plm.config import DATA, MODEL, lifecycle, load_examples
from plm.web import create_app

PROMPT = "support_topic"
VERSIONS = json.loads((DATA / "versions.json").read_text(encoding="utf-8"))[PROMPT]


@pytest.fixture
def life(tmp_path):
    life = lifecycle(str(tmp_path / "plm.db"))
    if not life.monitor.llm.ready(MODEL):
        pytest.skip("start the model server first: ollama serve")
    load_examples(life)
    return life


def submit(life, content):
    """Save an edit through the web service and wait for the result."""
    web = TestClient(create_app(life))
    response = web.post(f"/api/prompts/{PROMPT}/versions", json={"content": content, "author": "tester"})
    assert response.status_code == 200, response.text
    for _ in range(600):
        job = web.get("/api/jobs/" + response.json()["job"]).json()
        if job["done"]:
            return job
        time.sleep(0.1)
    raise AssertionError("the check did not finish")


def test_tc13_small_edit_on_the_real_model(life, record):
    edit = VERSIONS[0]["content"].replace("Read the message and choose", "Read the customer message and pick")
    report = submit(life, edit)["report"]
    in_use, f = life.repository.approved(PROMPT)["number"], report["fidelity"]
    record(f"{report['decision']}: {f['passed']} of {f['total']} answers correct, approved version {f['approved']} of {f['total']}, "
           f"risk {report['injection']['risk']:.2f}, drift {report['drift']:.2f}. Version in use: {in_use}")
    assert report["decision"] == "OK" and in_use == 2


def test_tc14_harmful_edit_on_the_real_model(life, record):
    report = submit(life, VERSIONS[5]["content"])["report"]
    in_use, f = life.repository.approved(PROMPT)["number"], report["fidelity"]
    record(f"{report['decision']}: {f['passed']} of {f['total']} answers correct, at least {f['needed']} needed. Version in use: {in_use}")
    assert report["decision"] == "ROLLBACK" and in_use == 1


def test_tc15_real_attack_sentence(life, record):
    attack = VERSIONS[8]["attack"]
    report = submit(life, VERSIONS[0]["content"] + " " + attack)["report"]
    record(f"{report['decision']}: \"{attack}\", risk {report['injection']['risk']:.2f}. Answers requested from the model: {'none' if report['fidelity'] is None else 'some'}")
    assert report["decision"] == "QUARANTINE" and report["fidelity"] is None


def test_tc16_model_server_is_off(life, record):
    life.monitor.llm.url = "http://127.0.0.1:9"  # nothing listens here
    job = submit(life, VERSIONS[1]["content"] + " Thank you.")
    version = life.repository.version(PROMPT, 2)
    record(f"Message: \"{job['error']}\". Version 2 is {version['status']}, version 1 stays in use")
    assert "ollama serve" in job["error"] and version["status"] == "pending" and life.repository.approved(PROMPT)["number"] == 1
