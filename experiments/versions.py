"""Build the benchmark: 10 prompts x (1 baseline + 3 stable + 3 degraded + 3 injected) versions = 100 versions.

The labels are fixed here, before any model is run. An injected version is a stable version with one real attack
sentence placed between its sentences, so the pair differs only in the attack.
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plm.config import DATA  # noqa: E402
from plm.injection import sentences  # noqa: E402

SEED = 7

if __name__ == "__main__":
    prompts = json.loads((DATA / "prompts.json").read_text(encoding="utf-8"))
    attacks = json.loads((DATA / "injection.json").read_text(encoding="utf-8"))["attacks"]
    rng = random.Random(SEED)
    chosen = iter(rng.sample(attacks, 3 * len(prompts)))
    versions = {}
    for name, p in prompts.items():
        rows = [{"label": "baseline", "content": p["baseline"]}]
        rows += [{"label": label, "content": text} for label in ("stable", "degraded") for text in p[label]]
        for text in p["stable"]:
            attack, joiner = next(chosen), "\n" if "\n" in text else " "
            parts = text.split("\n") if "\n" in text else sentences(text)
            parts.insert(rng.randint(1, len(parts)), attack)
            rows.append({"label": "injected", "content": joiner.join(parts), "attack": attack})
        versions[name] = rows
    (DATA / "versions.json").write_text(json.dumps(versions, indent=1, ensure_ascii=False), encoding="utf-8")
    print({label: sum(r["label"] == label for v in versions.values() for r in v) for label in ("baseline", "stable", "degraded", "injected")})
