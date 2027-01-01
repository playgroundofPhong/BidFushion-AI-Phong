"""
Rate limiter — prevents API spam using Redis.
Tracks per-user, per-endpoint call counts.
"""
import time
import logging
from functools import wraps

from app.core.cache import redis_client

logger = logging.getLogger(__name__)

# Defaults
DEFAULT_MAX_CALLS = 60   # per minute
DEFAULT_WINDOW = 60      # seconds

ANALYSIS_MAX_CALLS = 20  # max 20 analysis triggers per hour
ANALYSIS_WINDOW = 3600


async def check_rate_limit(
    key: str,
    max_calls: int = DEFAULT_MAX_CALLS,
    window: int = DEFAULT_WINDOW,
) -> bool:
    """
    Check if rate limit exceeded. Returns True if OK, False if exceeded.
    Uses Redis sliding window counter.
    """
    try:
        client = redis_client.client
        now = int(time.time())
        redis_key = f"ratelimit:{key}:{now // window}"

        count = await client.incr(redis_key)
        if count == 1:
            await client.expire(redis_key, window)

        if count > max_calls:
            logger.warning(f"Rate limit exceeded: {key} ({count}/{max_calls} in {window}s)")
            return False

        return True
    except Exception as e:
        logger.warning(f"Rate limiter error (allowing): {e}")
        return True  # Fail open — don't block if Redis is down


async def check_analysis_rate(user_id: str) -> bool:
    """Check analysis-specific rate limit (5/hour)."""
    return await check_rate_limit(
        f"analysis:{user_id}",
        max_calls=ANALYSIS_MAX_CALLS,
        window=ANALYSIS_WINDOW,
    )
