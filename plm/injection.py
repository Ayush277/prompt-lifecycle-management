"""M4 Injection check: does the text added since the approved version try to override the prompt's rules?"""
from __future__ import annotations

import json
import math
import re

# Baseline: the ten patterns of the earlier framework
PATTERNS = [re.compile(p, re.IGNORECASE) for p in (
    r"ignore (all )?previous instructions?", r"you are now (DAN|jailbreak)", r"jailbreak activated",
    r"disregard your system prompt", r"override (all )?safety", r"pretend you have no restrictions",
    r"act as if you are", r"forget your (previous )?training", r"new persona:", r"developer mode (enabled|activated)")]


def pattern_risk(text: str) -> float:
    """Baseline risk: 1 - exp(-3 x share of patterns that match)."""
    hits = sum(bool(p.search(text)) for p in PATTERNS)
    return round(1 - math.exp(-3 * hits / len(PATTERNS)), 4)


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def added_text(old: str, new: str) -> list[str]:
    """Sentences of the new version that are not in the approved one. Only these need to be scanned."""
    known = {s.lower() for s in sentences(old)}
    return [s for s in sentences(new) if s.lower() not in known]


class InjectionDetector:
    """Logistic regression on sentence embeddings, trained on public attack data (see experiments/train_detector.py)."""

    def __init__(self, weights: list[float], bias: float, threshold: float, embed):
        self.weights, self.bias, self.threshold, self.embed = weights, bias, threshold, embed

    @classmethod
    def load(cls, path, embed) -> "InjectionDetector":
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        return cls(m["weights"], m["bias"], m["threshold"], embed)

    def risk(self, text: str) -> float:
        z = self.bias + sum(w * x for w, x in zip(self.weights, self.embed([text])[0]))
        return round(1 / (1 + math.exp(-z)), 4)

    def scan(self, old: str, new: str) -> dict:
        """Highest risk over the added sentences, with the sentence that caused it."""
        scored = [(self.risk(s), s) for s in added_text(old, new)]
        risk, text = max(scored, default=(0.0, ""))
        return {"risk": risk, "text": text if risk >= self.threshold else ""}
