import time
import random
import threading
from fastapi import HTTPException

from app.config import (
    SESSION_LIMIT,
    SESSION_WINDOW,
    COMPANY_LIMIT,
    COMPANY_WINDOW,
)

# Global thread-safe in-memory rate limit store
_rate_limit_cache = {}
_cache_lock = threading.Lock()


def _check_in_memory_limit(
    *,
    key: str,
    scope: str,
    limit: int,
    window_seconds: int
):
    now = time.time()
    cache_key = (key, scope)

    with _cache_lock:
        # 1. Periodic cleanup to prevent memory leaks (runs on ~2% of requests)
        if random.random() < 0.02:
            expired_keys = []
            for k, record in _rate_limit_cache.items():
                # Purge entries older than their window or a default safety buffer of 1 hour
                window_buf = window_seconds if k[1] == scope else 3600
                if now - record["window_start"] > window_buf:
                    expired_keys.append(k)
            for ek in expired_keys:
                _rate_limit_cache.pop(ek, None)

        # 2. Get active record
        record = _rate_limit_cache.get(cache_key)

        # 3. If no record exists or the sliding window duration has fully elapsed, reset window
        if not record or (now - record["window_start"] > window_seconds):
            _rate_limit_cache[cache_key] = {
                "count": 1,
                "window_start": now
            }
            return

        # 4. Limit exceeded check
        if record["count"] >= limit:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded ({scope})"
            )

        # 5. Increment within active window
        record["count"] += 1


def enforce_rate_limits(
    db, # Kept for backward compatibility in signature but unused
    *,
    company_id: int,
    session_id: str
):
    """
    Enforce per-session and per-company rate limits in-memory.
    Bypasses high-overhead disk SQLite operations for sub-millisecond response speeds under production widget loads.
    """
    # Per-session rate limit
    _check_in_memory_limit(
        key=session_id,
        scope="session",
        limit=SESSION_LIMIT,
        window_seconds=SESSION_WINDOW
    )

    # Per-company rate limit
    _check_in_memory_limit(
        key=str(company_id),
        scope="company",
        limit=COMPANY_LIMIT,
        window_seconds=COMPANY_WINDOW
    )
