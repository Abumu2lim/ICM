import math
from datetime import UTC, datetime

HALF_LIFE_DAYS = 30
SATURATION = 20  # more uses than this add nothing


def usage_score(use_count: int, last_used_at: str | None, now: datetime | None = None) -> float:
    """0..1: how often a memory was used, fading if it has not been used lately."""
    if not use_count or not last_used_at:
        return 0.0
    now = now or datetime.now(UTC)
    last = datetime.fromisoformat(last_used_at).replace(tzinfo=UTC)  # SQLite stores UTC
    age_days = max(0.0, (now - last).total_seconds() / 86400)
    frequency = min(1.0, math.log1p(use_count) / math.log1p(SATURATION))
    return frequency * 0.5 ** (age_days / HALF_LIFE_DAYS)


def rank(relevance: float, importance: float, usage: float) -> float:
    """Relevance dominates; importance and usage only break near-ties."""
    return 0.8 * relevance + 0.1 * importance + 0.1 * usage
