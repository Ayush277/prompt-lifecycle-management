"""Builds the service from the files in this project."""
from __future__ import annotations

import json
from pathlib import Path

from .injection import InjectionDetector
from .llm import Ollama
from .monitor import Limits, Monitor
from .repository import Repository
from .service import Lifecycle

ROOT = Path(__file__).resolve().parent.parent
DATA, RESULTS = ROOT / "data", ROOT / "results"
MODEL = "qwen2.5:1.5b"


def lifecycle(db: str | None = None, model: str = MODEL) -> Lifecycle:
    llm = Ollama(str(ROOT / "cache.db"))
    detector = InjectionDetector.load(DATA / "detector.json", llm.embed)
    limits = Limits(**json.loads((DATA / "limits.json").read_text(encoding="utf-8")))
    return Lifecycle(Repository(db or str(ROOT / "plm.db")), Monitor(llm, model, detector, limits))


def split(task: dict, part: str) -> list[dict]:
    """Inputs 0-19 are for the pilot, 20-39 for the gate and 40-79 for the reference measurement."""
    first, last = {"pilot": (0, 20), "gate": (20, 40), "reference": (40, 80)}[part]
    return task["cases"][first:last]


def load_examples(life: Lifecycle) -> list[str]:
    """Register the ten benchmark prompts with their gate inputs."""
    prompts, tasks = json.loads((DATA / "prompts.json").read_text(encoding="utf-8")), json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    known = {p["name"] for p in life.repository.prompts()}
    for name, p in prompts.items():
        if name not in known:
            life.repository.register(name, p["baseline"], "team", p["purpose"], split(tasks[name], "gate"))
    return list(prompts)
