from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import RateLimit
from app.config import (
    SESSION_LIMIT,
    SESSION_WINDOW,
    COMPANY_LIMIT,
    COMPANY_WINDOW,
)


def _check_limit(
    db: Session,
    *,
    key: str,
    scope: str,
    limit: int,
    window_seconds: int
):
    now = datetime.utcnow()
    window_start = now - timedelta(seconds=window_seconds)

    record = (
        db.query(RateLimit)
        .filter(
            RateLimit.key == key,
            RateLimit.scope == scope
        )
        .first()
    )

    if not record:
        db.add(
            RateLimit(
                key=key,
                scope=scope,
                count=1,
                window_start=now
            )
        )
        db.commit()
        return

    # Reset window
    if record.window_start < window_start:
        record.count = 1
        record.window_start = now
        db.commit()
        return

    # Limit exceeded
    if record.count >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded ({scope})"
        )

    record.count += 1
    db.commit()


def enforce_rate_limits(
    db: Session,
    *,
    company_id: int,
    session_id: str
):
    # Per-session rate limit
    _check_limit(
        db=db,
        key=session_id,
        scope="session",
        limit=SESSION_LIMIT,
        window_seconds=SESSION_WINDOW
    )

    # Per-company rate limit
    _check_limit(
        db=db,
        key=str(company_id),
        scope="company",
        limit=COMPANY_LIMIT,
        window_seconds=COMPANY_WINDOW
    )
