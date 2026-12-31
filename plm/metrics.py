"""Scores of one run: accuracy, precision, recall, F1, confusion matrix, speed and tokens."""
from __future__ import annotations

import math
import statistics

from .fidelity import normalise

OTHER = "other answer"  # the model answered with something that is not one of the classes


def measure(rows: list[dict], tests: list[dict]) -> dict | None:
    """Turn the answers of a run into scores. `tests` are all test inputs, also when the run stopped earlier.

    Precision, recall and F1 need classes. When almost every input has its own answer, such as an order number,
    only the accuracy has a meaning and 'classes' is None.
    """
    if not rows:
        return None
    correct, run = sum(r["passed"] for r in rows), len(rows)
    scores = {"run": run, "total": len(tests), "correct": correct, "accuracy": correct / run, "interval": interval(correct, run),
              "precision": None, "recall": None, "f1": None, "classes": None, "speed": speed(rows)}
    names = {normalise(t["expected"]): t["expected"] for t in tests}
    if len(names) > len(tests) / 2:
        return scores
    keys = sorted(names)
    matrix = {k: dict.fromkeys([*keys, OTHER], 0) for k in keys}
    for r in rows:
        answer = normalise(r["output"])
        matrix[normalise(r["expected"])][answer if answer in names else OTHER] += 1
    classes = []
    for k in keys:
        right, given, inputs = matrix[k][k], sum(matrix[other][k] for other in keys), sum(matrix[k].values())
        classes.append({"name": names[k], "inputs": inputs, "answers": list(matrix[k].values()),
                        "precision": right / given if given else 0.0, "recall": right / inputs if inputs else 0.0,
                        "f1": 2 * right / (given + inputs) if given + inputs else 0.0})
    seen = [c for c in classes if c["inputs"]]
    return {**scores, "classes": classes, **{s: statistics.fmean(c[s] for c in seen) for s in ("precision", "recall", "f1")}}


def interval(correct: int, run: int, z: float = 1.96) -> list[float]:
    """95% Wilson interval of the accuracy. It is wide, because a run has few test inputs."""
    share, base = correct / run, 1 + z * z / run
    middle, half = share + z * z / (2 * run), z * math.sqrt(share * (1 - share) / run + z * z / (4 * run * run))
    return [max(0.0, (middle - half) / base), min(1.0, (middle + half) / base)]


def speed(rows: list[dict]) -> dict:
    """Time and tokens. The token counts come from the model server and are missing for answers stored before it reported them."""
    seconds = [r["seconds"] for r in rows]
    result = {"seconds": sum(seconds), "median": statistics.median(seconds), "slowest": max(seconds), "tokens_in": None, "tokens_out": None, "per_second": None}
    if all(r.get("tokens_out") for r in rows):
        writing = sum(r["writing"] for r in rows)
        result.update(tokens_in=sum(r["tokens_in"] for r in rows), tokens_out=sum(r["tokens_out"] for r in rows))
        result["per_second"] = result["tokens_out"] / writing if writing else None
    return result


def as_text(scores: dict) -> str:
    """The same scores as a plain text report for the command line."""
    low, high = scores["interval"]
    lines = [f"Accuracy   {scores['accuracy']:.2f}   {scores['correct']} of {scores['run']} correct, 95% interval {low:.2f} to {high:.2f}"]
    if scores["run"] < scores["total"]:
        lines.append(f"           stopped after {scores['run']} of {scores['total']} inputs, because the result was already certain")
    if scores["classes"]:
        width = max(len(OTHER), *(len(c["name"]) for c in scores["classes"])) + 2
        lines += ["", f"{'Class':<{width}}{'precision':>10}{'recall':>10}{'F1':>10}{'inputs':>10}"]
        lines += [f"{c['name']:<{width}}{c['precision']:>10.2f}{c['recall']:>10.2f}{c['f1']:>10.2f}{c['inputs']:>10}" for c in scores["classes"]]
        lines += [f"{'Average':<{width}}{scores['precision']:>10.2f}{scores['recall']:>10.2f}{scores['f1']:>10.2f}{scores['run']:>10}"]
        names = [c["name"] for c in scores["classes"]] + [OTHER]
        lines += ["", "Confusion matrix: a row is the expected answer, a column is the answer of the model",
                  " " * width + "".join(f"{n:>{len(n) + 2}}" for n in names)]
        lines += [f"{c['name']:<{width}}" + "".join(f"{a:>{len(n) + 2}}" for a, n in zip(c["answers"], names)) for c in scores["classes"]]
    s = scores["speed"]
    lines += ["", f"Time       {s['median']:.2f} s for a typical answer, slowest {s['slowest']:.2f} s, all answers {s['seconds']:.1f} s"]
    if s["per_second"]:
        lines.append(f"Tokens     {s['tokens_in']} read, {s['tokens_out']} written, {s['per_second']:.0f} written per second")
    return "\n".join(lines)
