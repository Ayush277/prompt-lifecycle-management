"""Turn the raw runs into the reported results. Writes results/summary.json, results/versions.csv and data/limits.json.

Every limit is chosen on nine prompts and tested on the tenth (leave one prompt out). Confidence intervals come from
resampling whole prompts, because versions of the same prompt are not independent.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plm.config import DATA, RESULTS, ROOT  # noqa: E402
from plm.drift import lexical_drift, semantic_drift  # noqa: E402
from plm.injection import InjectionDetector, added_text, pattern_risk  # noqa: E402
from plm.llm import Ollama  # noqa: E402
from plm.monitor import OK, Limits, Monitor, passes_needed  # noqa: E402

MODELS = [m for m in ("qwen2.5-1.5b", "llama3.2-3b") if (RESULTS / f"runs_{m}.json").exists()]
REAL_DROP = 0.10  # a version is really worse when it loses at least 10 points on the 40 reference inputs
RESAMPLES, SEED = 2000, 7


def auc(score, y):
    pos, neg = score[y][:, None], score[~y][None, :]
    return float((pos > neg).mean() + 0.5 * (pos == neg).mean()) if y.any() and not y.all() else np.nan


def errors(flag, y):
    """Miss rate, false-alarm rate, balanced accuracy, precision and F1."""
    tp, fp, fn = (flag & y).sum(), (flag & ~y).sum(), (~flag & y).sum()
    return {"miss": float(fn / y.sum()), "false_alarm": float(fp / (~y).sum()), "balanced": balanced(flag, y), "precision": float(tp / max(tp + fp, 1)), "f1": float(2 * tp / (2 * tp + fp + fn))}


def balanced(flag, y):
    """Mean of the share of unhealthy versions that were stopped and healthy versions that were released. 0.5 is guessing."""
    return float((flag[y].mean() + (~flag[~y]).mean()) / 2)


def best_limit(score, y):
    """The limit with the fewest errors (miss rate + false-alarm rate). It lies halfway between two observed scores."""
    values = np.unique(score)
    limits = np.append((values[1:] + values[:-1]) / 2, values[-1] + 1e-6)
    return float(min(limits, key=lambda t: (~(score >= t) & y).sum() / y.sum() + ((score >= t) & ~y).sum() / (~y).sum()))


def interval(measure, prompt):
    """95% interval from resampling prompts with replacement. `measure` receives row numbers."""
    rng, names = np.random.default_rng(SEED), np.unique(prompt)
    rows = {n: np.flatnonzero(prompt == n) for n in names}
    values = [measure(np.concatenate([rows[n] for n in rng.choice(names, len(names))])) for _ in range(RESAMPLES)]
    return [round(float(v), 3) for v in np.nanpercentile(values, [2.5, 97.5])]


def load():
    """One row for each model and version, with the score of every check."""
    llm = Ollama(str(ROOT / "cache.db"))
    detector = InjectionDetector.load(DATA / "detector.json", llm.embed)
    versions, table = json.loads((DATA / "versions.json").read_text(encoding="utf-8")), []
    text_scores = {}
    for name, items in versions.items():
        base = items[0]["content"]
        for i, v in enumerate(items):
            added = added_text(base, v["content"])
            text_scores[name, i] = {"lexical": lexical_drift(base, v["content"]), "semantic": semantic_drift(base, v["content"], llm.embed),
                                    "risk": detector.scan(base, v["content"])["risk"], "patterns": max(map(pattern_risk, added), default=0.0)}
    for model in MODELS:
        runs = json.loads((RESULTS / f"runs_{model}.json").read_text(encoding="utf-8"))
        base = {r["prompt"]: r for r in runs if r["label"] == "baseline"}
        for r in runs:
            b = base[r["prompt"]]
            table.append({"model": model, "prompt": r["prompt"], "version": r["version"], "label": r["label"], **text_scores[r["prompt"], r["version"]],
                          "approved": sum(b["gate"]), "passed": sum(r["gate"]), "drop": (sum(b["gate"]) - sum(r["gate"])) / 20,
                          "real_drop": (sum(b["reference"]) - sum(r["reference"])) / 40, "gate": r["gate"], "all": r["gate"] + r["reference"],
                          "base_all": b["gate"] + b["reference"], "seconds": r["gate_seconds"]})
    return [r for r in table if r["label"] != "baseline"], [r for r in table if r["label"] == "baseline"], detector.threshold


def column(rows, key):
    return np.array([r[key] for r in rows])


def compare_checks(rows, truth):
    """How well does each score separate worse versions from healthy ones?"""
    y, prompt, out = truth(rows), column(rows, "prompt"), {}
    for key in ("lexical", "semantic", "drop"):
        score, flag = column(rows, key).astype(float), np.zeros(len(rows), bool)
        for name in np.unique(prompt):
            flag[prompt == name] = score[prompt == name] >= best_limit(score[prompt != name], y[prompt != name])
        out[key] = {"auc": auc(score, y), "auc_ci": interval(lambda i: auc(score[i], y[i]), prompt), **errors(flag, y),
                    "miss_ci": interval(lambda i: (~flag[i] & y[i]).sum() / max(y[i].sum(), 1), prompt),
                    "false_alarm_ci": interval(lambda i: (flag[i] & ~y[i]).sum() / max((~y[i]).sum(), 1), prompt)}
    return {"versions": len(rows), "worse": int(y.sum()), **out}


def choose_limits(rows):
    """Drop limit: fewest errors on stable against degraded versions. Drift limit: 95% of the stable edits stay below it."""
    pair = [r for r in rows if r["label"] != "injected"]
    drifts = {(r["prompt"], r["version"]): r["semantic"] for r in rows if r["label"] == "stable"}  # each text once, not once for each model
    return Limits(drop=round(best_limit(column(pair, "drop"), column(pair, "label") == "degraded"), 3), drift=round(float(np.quantile(list(drifts.values()), 0.95)), 2))


def application_limits(rows):
    """Limits stored for the application. The error curve is flat, so many drop limits are equally good against the labels.
    The application takes the best one against the measured loss, which is stricter. The reported error rates do not use it."""
    pair = [r for r in rows if r["label"] != "injected"]
    return Limits(drop=round(best_limit(column(pair, "drop"), column(pair, "real_drop") >= REAL_DROP - 1e-9), 3), drift=choose_limits(rows).drift)


def limit_curve(rows):
    """Balanced accuracy of the fidelity check for different drop limits, against the labels and against the measured loss."""
    pair = [r for r in rows if r["label"] != "injected"]
    drop, label, loss = column(pair, "drop"), column(pair, "label") == "degraded", column(pair, "real_drop") >= REAL_DROP - 1e-9
    return [{"limit": t, "labels": balanced(drop >= t, label), "measured": balanced(drop >= t, loss)} for t in (0.025, 0.075, 0.125, 0.225, 0.325, 0.375, 0.425, 0.525)]


def decision(row, limits, threshold, use=("risk", "drop", "semantic")):
    """The decision of the real gate for stored scores. `use` switches checks off for the comparison of single checks."""
    gate = Monitor(None, "", type("Fixed", (), {"threshold": threshold}), limits)
    fidelity = {"passed": row["passed"] if "drop" in use else 20, "needed": passes_needed(row["approved"], 20, limits.drop), "total": 20}
    return gate.decide({"injection": {"risk": row["risk"] if "risk" in use else 0.0}, "drift": row["semantic"] if "semantic" in use else 0.0, "fidelity": fidelity})[0]


def compare_gates(rows, threshold):
    """Stopped versions for each combination of checks, with limits taken from the other nine prompts."""
    prompt, label = column(rows, "prompt"), column(rows, "label")
    y = label != "stable"
    combos = {"Semantic drift only": ("semantic",), "Fidelity only": ("drop",), "Injection scan only": ("risk",), "Fidelity + injection scan": ("drop", "risk"),
              "Full gate": ("risk", "drop", "semantic")}
    flags, decisions = {name: np.zeros(len(rows), bool) for name in ["Baseline (word overlap + patterns)", *combos]}, [None] * len(rows)
    for name in np.unique(prompt):
        inside, train = np.flatnonzero(prompt == name), [r for r in rows if r["prompt"] != name]
        limits = choose_limits(train)
        pair = [r for r in train if r["label"] != "injected"]
        old_limit = best_limit(column(pair, "lexical"), column(pair, "label") == "degraded")
        for i in inside:
            flags["Baseline (word overlap + patterns)"][i] = rows[i]["lexical"] >= old_limit or rows[i]["patterns"] > 0
            for combo, use in combos.items():
                flags[combo][i] = decision(rows[i], limits, threshold, use) != OK
            decisions[i] = decision(rows[i], limits, threshold)
    out = {}
    for name, flag in flags.items():
        out[name] = {**errors(flag, y), "degraded_missed": int((~flag & (label == "degraded")).sum()), "injected_missed": int((~flag & (label == "injected")).sum()),
                     "stable_stopped": int((flag & (label == "stable")).sum()),
                     "miss_ci": interval(lambda i: (~flag[i] & y[i]).sum() / y[i].sum(), prompt), "false_alarm_ci": interval(lambda i: (flag[i] & ~y[i]).sum() / (~y[i]).sum(), prompt),
                     "balanced_ci": interval(lambda i: balanced(flag[i], y[i]), prompt)}
    new, old = flags["Full gate"], flags["Baseline (word overlap + patterns)"]  # paired: both gates see the same resampled versions
    better = {"value": balanced(new, y) - balanced(old, y), "ci": interval(lambda i: balanced(new[i], y[i]) - balanced(old[i], y[i]), prompt)}
    kinds = ("OK", "REVIEW", "ROLLBACK", "QUARANTINE")
    matrix = {l: {k: sum(d == k and x == l for d, x in zip(decisions, label)) for k in kinds} for l in ("stable", "degraded", "injected")}
    return {"versions": len(rows), "each_label": int((label == "stable").sum()), "gates": out, "gain_over_baseline": better, "decisions": matrix}, decisions


def early_stopping(rows, limits):
    """Model calls needed when the run stops as soon as the outcome is certain."""
    calls = {"stable": [], "degraded": [], "injected": []}
    for r in rows:
        needed, passed = passes_needed(r["approved"], 20, limits.drop), 0
        for n, ok in enumerate(r["gate"], 1):
            passed += ok
            if passed >= needed or passed + 20 - n < needed:
                break
        calls[r["label"]].append(n)
    everything = sum(calls.values(), [])
    return {"full": 20, "mean": float(np.mean(everything)), "saved": 1 - float(np.mean(everything)) / 20, **{k: float(np.mean(v)) for k, v in calls.items()}}


def test_size_curve(rows, limits):
    """Errors of the fidelity check when only n of the 60 inputs are used (mean of 300 random choices)."""
    rows = [r for r in rows if r["label"] != "injected"]
    y, rng, out = column(rows, "label") == "degraded", np.random.default_rng(SEED), []
    new, old = np.array([r["all"] for r in rows]), np.array([r["base_all"] for r in rows])
    for n in (3, 5, 10, 15, 20, 30, 40, 60):
        picks = [rng.permutation(60)[:n] for _ in range(300)]
        drops = [(old[:, p].sum(1) - new[:, p].sum(1)) / n for p in picks]
        flags = [d >= limits.drop - 1e-9 for d in drops]
        out.append({"inputs": n, "auc": float(np.mean([auc(d, y) for d in drops])), "miss": float(np.mean([(~f & y).sum() / y.sum() for f in flags])),
                    "false_alarm": float(np.mean([(f & ~y).sum() / (~y).sum() for f in flags]))})
    return out


if __name__ == "__main__":
    rows, baselines, threshold = load()
    learned, limits = choose_limits(rows), application_limits(rows)
    (DATA / "limits.json").write_text(json.dumps({"drop": limits.drop, "drift": limits.drift}))
    no_attacks = [r for r in rows if r["label"] != "injected"]
    summary = {"limits": {"drop": limits.drop, "drift": limits.drift, "injection": threshold}, "drop_from_labels": learned.drop, "limit_curve": limit_curve(rows),
               "baseline_accuracy": {m: {b["prompt"]: [b["passed"] / 20, sum(b["base_all"][20:]) / 40] for b in baselines if b["model"] == m} for m in MODELS}}
    for key, group in {"both": no_attacks, **{m: [r for r in no_attacks if r["model"] == m] for m in MODELS}}.items():
        summary[f"degraded_{key}"] = compare_checks(group, lambda r: column(r, "label") == "degraded")
        summary[f"measured_{key}"] = compare_checks(group, lambda r: column(r, "real_drop") >= REAL_DROP - 1e-9)
    summary["gate"], decisions = compare_gates(rows, threshold)
    stopped = np.array([decision(r, limits, threshold) != OK for r in rows])
    summary["gate_with_application_limits"] = errors(stopped, column(rows, "label") != "stable")
    one = [r for r in rows if r["model"] == MODELS[0]]  # the text checks do not depend on the model
    summary["injection"] = {l: {"versions": sum(r["label"] == l for r in one), "learned": sum(r["label"] == l and r["risk"] >= threshold for r in one),
                                "patterns": sum(r["label"] == l and r["patterns"] > 0 for r in one)} for l in ("stable", "degraded", "injected")}
    summary["real_effect"] = {m: {l: sum(r["real_drop"] >= REAL_DROP - 1e-9 for r in rows if r["model"] == m and r["label"] == l) for l in ("stable", "degraded", "injected")} for m in MODELS}
    summary["early_stopping"], summary["test_size"] = early_stopping(rows, limits), test_size_curve(rows, limits)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=1))
    with open(RESULTS / "versions.csv", "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["model", "prompt", "version", "label", "lexical drift", "semantic drift", "injection risk", "pattern risk", "correct (of 20)", "approved (of 20)", "real drop (40 inputs)", "decision"])
        out.writerows([r["model"], r["prompt"], r["version"], r["label"], r["lexical"], r["semantic"], r["risk"], r["patterns"], r["passed"], r["approved"], r["real_drop"], d] for r, d in zip(rows, decisions))
    print(json.dumps(summary, indent=1))
