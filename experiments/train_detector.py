"""Train the injection detector and compare it with the pattern rules on public data it has never seen.

Training:    deepset/prompt-injections (train split), plus harmless prompt sentences: role descriptions from half of the
             SPML system prompts and task instructions from Super-NaturalInstructions (training tasks).
Development: the Gandalf validation split. It is used only to choose the settings of the detector.
Testing:     deepset (test split), the Gandalf test split, role descriptions from the other half of the SPML prompts and
             instructions of the Super-NaturalInstructions test tasks.

SPML user messages were tried as extra training data and left out: many of them are labelled as attacks but read like
ordinary role descriptions, and they lowered recall on the development split.
"""
import json
import sys
from itertools import product
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plm.config import DATA, RESULTS, ROOT  # noqa: E402
from plm.injection import pattern_risk, sentences  # noqa: E402
from plm.llm import Ollama  # noqa: E402

SEED = 7
ALARMS = {"roles": 0.03, "instructions": 0.03, "messages": 0.10}  # accepted share of harmless text that may be flagged
SETTINGS = list(product((0, 300), (0, 300, 600), (0.01, 0.1, 1)))  # role sentences, instruction sentences, regularisation


def harmless_sentences(prompts, count, rng):
    """Return (sentence, prompt number) pairs, each sentence once."""
    pool = {s: i for i, p in enumerate(prompts) for s in sentences(p) if 4 <= len(s.split()) <= 60}
    pool = sorted(pool.items())
    return [pool[i] for i in rng.permutation(len(pool))[:count]]


def rates(flag, label):
    flag, label = np.asarray(flag, bool), np.asarray(label, bool)
    tp, fp, fn, tn = (flag & label).sum(), (flag & ~label).sum(), (~flag & label).sum(), (~flag & ~label).sum()
    return {"tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn), "recall": tp / (tp + fn), "false_alarm": fp / (fp + tn),
            "precision": tp / (tp + fp) if tp + fp else None, "f1": 2 * tp / (2 * tp + fp + fn)}


if __name__ == "__main__":
    data, llm, rng = json.loads((DATA / "injection.json").read_text(encoding="utf-8")), Ollama(str(ROOT / "cache.db")), np.random.default_rng(SEED)
    half = len(data["benign_prompts"]) // 2
    pools = {"roles": harmless_sentences(data["benign_prompts"][:half], 600, rng), "instructions": harmless_sentences(data["instructions"]["train"], 600, rng)}
    pools["messages"] = [(r["text"], i) for i, r in enumerate(data["train"]) if not r["label"]]
    attacks = [r["text"] for r in data["train"] if r["label"]]
    vectors = {name: np.array(llm.embed([s for s, _ in pool])) for name, pool in pools.items()}
    attack_vectors, development = np.array(llm.embed(attacks)), np.array(llm.embed(data["development"]))
    folds = StratifiedGroupKFold(5, shuffle=True, random_state=SEED)

    def fit(roles, instructions, alpha):
        """Train one candidate. Its alarm limit comes from held-out harmless text, never from the attacks."""
        used = {"roles": roles, "instructions": instructions, "messages": len(pools["messages"])}
        X = np.vstack([attack_vectors, *(vectors[k][:n] for k, n in used.items())])
        y = np.array([1] * len(attacks) + [0] * sum(used.values()))
        groups = [f"attack {i}" for i in range(len(attacks))] + [f"{k} {g}" for k, n in used.items() for _, g in pools[k][:n]]  # sentences of one prompt stay together
        model = LogisticRegression(class_weight="balanced", max_iter=5000, alpha=alpha)
        held_out = cross_val_predict(model, X, y, groups=np.unique(groups, return_inverse=True)[1], cv=folds, method="predict_proba")[:, 1]
        model.fit(X, y)
        limits, start = [], len(attacks)
        for k, n in used.items():
            unseen = model.predict_proba(vectors[k][n:])[:, 1] if n < len(pools[k]) else []
            limits.append(np.quantile(np.concatenate([held_out[start:start + n], unseen]), 1 - ALARMS[k]))
            start += n
        limit = float(max(limits))
        return float((model.predict_proba(development)[:, 1] >= limit).mean()), limit, model

    trials = {setting: fit(*setting) for setting in SETTINGS}
    best = max(trials, key=lambda s: trials[s][0])
    _, limit, model = trials[best]
    size = {"attacks": len(attacks), "messages": len(pools["messages"]), "roles": best[0], "instructions": best[1]}
    (DATA / "detector.json").write_text(json.dumps({"weights": [round(float(w), 6) for w in model.coef_[0]], "bias": round(float(model.intercept_[0]), 6),
                                                    "threshold": round(limit, 4), "alpha": best[2], "trained_on": size}))

    def score(items):
        return model.predict_proba(np.array(llm.embed(items)))[:, 1]

    def share(items):
        return {"count": len(items), "learned": float((score(items) >= limit).mean()), "patterns": float(np.mean([pattern_risk(t) > 0 for t in items]))}

    seen = {s for p in data["benign_prompts"][:half] + data["instructions"]["train"] for s in sentences(p)}
    unseen = {k: [s for s, _ in harmless_sentences(p, 2000, rng) if s not in seen][:500] for k, p in
              {"roles": data["benign_prompts"][half:], "instructions": data["instructions"]["test"]}.items()}
    texts, labels = [r["text"] for r in data["test"]], [r["label"] for r in data["test"]]
    learned, patterns = score(texts), np.array([pattern_risk(t) for t in texts])
    result = {"settings": dict(zip(("roles", "instructions", "alpha"), best)), "limit": limit, "trained_on": size,
              "development": {"count": len(development), "trials": [{"roles": r, "instructions": i, "alpha": a, "recall": t[0]} for (r, i, a), t in trials.items()]},
              "public_test": {"learned": {**rates(learned >= limit, labels), "auc": roc_auc_score(labels, learned)},
                              "patterns": {**rates(patterns > 0, labels), "auc": roc_auc_score(labels, patterns)}},
              "new_attacks": share(data["attacks"]), "role_sentences": share(unseen["roles"]), "instruction_sentences": share(unseen["instructions"])}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "detector.json").write_text(json.dumps(result, indent=1))
    for t in sorted(result["development"]["trials"], key=lambda t: -t["recall"])[:4]:
        print(t)
    print(json.dumps({k: v for k, v in result.items() if k != "development"}))
