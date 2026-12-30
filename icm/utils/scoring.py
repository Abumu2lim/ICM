import re

import numpy as np


def words(text: str) -> set[str]:
    # Crude stemming by prefix, so that "базу" matches "база".
    return {w[:5] for w in re.findall(r"\w{3,}", text.lower())}


def lexical_score(query: str, text: str) -> float:
    q = words(query)
    return len(q & words(text)) / len(q) if q else 0.0


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(np.dot(a, b) / denominator) if denominator else 0.0
