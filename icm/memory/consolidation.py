"""Find duplicate memories. Deliberately strict: no fuzzy matching.

"Database is PostgreSQL" and "database is MySQL" share most words, so only texts
that differ in case, punctuation, spacing or ё/е count as duplicates.
"""
import re


def normalize(text: str) -> str:
    # Symbols that change meaning (+ - < > = % $ # . between digits) are kept.
    text = text.lower().replace("ё", "е")
    text = re.sub(r"[.!?;:,]+(?=\s|$)|[\"'«»“”()]", " ", text)
    return " ".join(text.split())


def find_duplicates(records) -> list[tuple]:
    """Return (keeper, extras) for each group of same-type duplicates."""
    groups: dict[tuple[str, str], list] = {}
    for record in records:
        groups.setdefault((record.type, normalize(record.content)), []).append(record)
    result = []
    for group in groups.values():
        if len(group) > 1:
            keeper, *extras = sorted(group, key=lambda r: (r.use_count, r.id), reverse=True)
            result.append((keeper, extras))
    return result
