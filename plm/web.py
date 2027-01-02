"""Web page: a small JSON API on top of the lifecycle service, and one HTML page that uses it."""
from __future__ import annotations

import json
import threading
import uuid
from collections import Counter
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .config import DATA
from .llm import LLMUnavailable
from .metrics import measure
from .service import Lifecycle

PAGE = Path(__file__).parent / "page.html"


class Edit(BaseModel):
    content: str
    author: str = Field(min_length=1)
    note: str = ""


class Action(BaseModel):
    author: str = Field(min_length=1)
    reason: str = Field(min_length=1)


def create_app(life: Lifecycle) -> FastAPI:
    app, store, jobs = FastAPI(title="Prompt Lifecycle Management"), life.repository, {}

    @app.exception_handler(KeyError)
    async def not_found(_, error):
        return JSONResponse({"detail": str(error.args[0])}, 404)

    @app.exception_handler(ValueError)
    async def refused(_, error):
        return JSONResponse({"detail": str(error)}, 422)

    @app.exception_handler(LLMUnavailable)
    async def no_model(_, error):
        return JSONResponse({"detail": str(error)}, 503)

    def start_check(name: str, number: int) -> dict:
        """Check a version in the background. The page polls the job, which always holds the latest partial report."""
        job = {"name": name, "number": number, "report": {}, "done": False, "error": None}
        jobs[(key := uuid.uuid4().hex)] = job

        def work():
            try:
                job["report"] = life.check(name, number, full=True, fresh=True, on_progress=lambda report: job.update(report=report))
            except (LLMUnavailable, ValueError) as error:
                job["error"] = str(error)
            except Exception as error:  # the page must never wait for a check that has already failed
                job["error"] = f"The check failed: {error}"
            finally:
                job["done"] = True
        threading.Thread(target=work, daemon=True).start()
        return {"job": key, "number": number}

    @app.get("/", include_in_schema=False)
    def page():
        return FileResponse(PAGE)

    @app.get("/api/status")
    def status():
        monitor = life.monitor
        return {"model": monitor.model, "model_ready": monitor.llm.ready(monitor.model), "log_entries": len(store.events()), "problems": store.verify(),
                "limits": {"drop": monitor.limits.drop, "drift": monitor.limits.drift, "injection": monitor.detector.threshold}}

    @app.get("/api/prompts")
    def prompts():
        """Every prompt with the status of its last version and the number of versions in each status."""
        listed = []
        for p in store.prompts():
            states = [v["status"] for v in store.versions(p["name"])]
            listed.append({**p, "versions": len(states), "latest": states[-1], "states": Counter(states)})
        return listed

    @app.get("/api/prompts/{name}")
    def prompt(name: str):
        return {"name": name, "approved": store.approved(name)["number"], "versions": store.versions(name),
                "tests": len(store.tests(name)), "checks": store.checks(name), "events": store.events(name)}

    @app.get("/api/prompts/{name}/examples")
    def examples(name: str):
        """Ready-made edits from the benchmark, for the demonstration."""
        versions = json.loads((DATA / "versions.json").read_text(encoding="utf-8")).get(name, [])
        return [{"label": v["label"], "content": v["content"]} for v in versions if v["label"] != "baseline"]

    @app.get("/api/jobs/{key}")
    def job(key: str):
        """The latest state of a running check, with the scores of the answers so far."""
        job = dict(jobs[key])
        fidelity = job["report"].get("fidelity") or {}
        return {**job, "scores": measure(fidelity.get("rows", []), store.tests(job["name"]))}

    @app.get("/api/prompts/{name}/versions/{number}/metrics")
    def metrics(name: str, number: int):
        return life.metrics(name, number)

    @app.post("/api/prompts/{name}/versions")
    def submit(name: str, edit: Edit):
        return start_check(name, store.commit(name, edit.content.strip(), edit.author, edit.note))

    @app.post("/api/prompts/{name}/versions/{number}/check")
    def check_again(name: str, number: int):
        """For a version that stayed pending because the model server was not running."""
        store.version(name, number)
        return start_check(name, number)

    @app.post("/api/prompts/{name}/versions/{number}/approve")
    def approve(name: str, number: int, action: Action):
        life.review(name, number, True, action.author, action.reason)

    @app.post("/api/prompts/{name}/versions/{number}/reject")
    def reject(name: str, number: int, action: Action):
        life.review(name, number, False, action.author, action.reason)

    @app.post("/api/prompts/{name}/versions/{number}/restore")
    def restore(name: str, number: int, action: Action):
        return {"number": life.restore(name, number, action.author, action.reason)}

    return app
