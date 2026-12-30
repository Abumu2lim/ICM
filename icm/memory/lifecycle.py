from datetime import UTC, datetime, timedelta

ACTIVE, DONE, ARCHIVED, EXPIRED = "active", "done", "archived", "expired"


def created_within(created_at: str, days: float | None, now: datetime | None = None) -> bool:
    if days is None:
        return True
    now = now or datetime.now(UTC)
    created = datetime.fromisoformat(created_at).replace(tzinfo=UTC)  # SQLite stores UTC
    return created >= now - timedelta(days=days)


def state(status: str, expires_at: str | None, now: datetime | None = None) -> str:
    """Only ACTIVE memories are searched and put into requests."""
    if status != ACTIVE or not expires_at:
        return status
    now = now or datetime.now(UTC)
    expires = datetime.fromisoformat(expires_at).replace(tzinfo=UTC)  # SQLite stores UTC
    return EXPIRED if expires <= now else ACTIVE
