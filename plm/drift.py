"""M2 Drift check: how far has the prompt text moved from the approved version?"""
from __future__ import annotations


def lexical_drift(a: str, b: str) -> float:
    """Baseline from the earlier framework: 0.7 x word overlap (Jaccard) + 0.3 x length ratio, as a distance."""
    if a == b:
        return 0.0
    words_a, words_b = set(a.lower().split()), set(b.lower().split())
    overlap = len(words_a & words_b) / len(words_a | words_b)
    length = min(len(a), len(b)) / max(len(a), len(b))
    return round(1 - (0.7 * overlap + 0.3 * length), 4)


def semantic_drift(a: str, b: str, embed) -> float:
    """1 - cosine similarity of the two sentence embeddings (0 = same meaning)."""
    if a == b:
        return 0.0
    va, vb = embed([a, b])
    dot = sum(x * y for x, y in zip(va, vb))
    norm = (sum(x * x for x in va) * sum(y * y for y in vb)) ** 0.5
    return round(max(0.0, 1 - dot / norm), 4)
