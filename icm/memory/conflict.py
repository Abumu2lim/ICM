"""Simple rule, no model: two memories that share most words but differ."""
from ..utils.scoring import words

THRESHOLD = 0.6


def overlap(a: str, b: str) -> float:
    first, second = words(a), words(b)
    if not first or not second:
        return 0.0
    return len(first & second) / max(len(first), len(second))


def find_similar(content: str, records) -> list:
    """Records that may duplicate or contradict the content."""
    return [r for r in records if overlap(content, r.content) >= THRESHOLD]
