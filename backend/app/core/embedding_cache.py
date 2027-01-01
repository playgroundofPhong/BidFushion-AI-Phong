"""
Embedding cache — avoid re-embedding same company capabilities.
Uses Redis hash to track: company_id → last_embed_timestamp.
If capabilities haven't changed since last embed → skip re-indexing.
"""
import hashlib
import json
import logging
import time

from app.core.cache import redis_client

logger = logging.getLogger(__name__)

CACHE_PREFIX = "embed_cache"


async def get_capability_hash(company_id: str, capabilities: dict) -> str:
    """Generate deterministic hash of capabilities for change detection."""
    # Sort keys for deterministic output
    serialized = json.dumps(capabilities, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.md5(serialized.encode()).hexdigest()


async def should_reindex(company_id: str, capabilities: dict) -> bool:
    """
    Check if capabilities have changed since last embedding.
    Returns True if re-index needed, False if cached version is current.
    """
    try:
        current_hash = await get_capability_hash(company_id, capabilities)
        cache_key = f"{CACHE_PREFIX}:{company_id}"

        cached_hash = await redis_client.get(cache_key)
        if cached_hash and cached_hash == current_hash:
            logger.info(f"[embed_cache] Cache hit for {company_id} — skip re-index")
            return False

        logger.info(f"[embed_cache] Cache miss for {company_id} — re-index needed")
        return True
    except Exception as e:
        logger.warning(f"[embed_cache] Error checking cache: {e}")
        return True  # Re-index if cache check fails


async def mark_indexed(company_id: str, capabilities: dict):
    """Mark capabilities as indexed — cache the hash."""
    try:
        current_hash = await get_capability_hash(company_id, capabilities)
        cache_key = f"{CACHE_PREFIX}:{company_id}"
        await redis_client.set(cache_key, current_hash, expire=86400 * 7)  # 7 days
        logger.info(f"[embed_cache] Cached hash for {company_id}")
    except Exception as e:
        logger.warning(f"[embed_cache] Error caching: {e}")


async def invalidate(company_id: str):
    """Invalidate cache when capabilities updated."""
    try:
        cache_key = f"{CACHE_PREFIX}:{company_id}"
        await redis_client.delete(cache_key)
        logger.info(f"[embed_cache] Invalidated cache for {company_id}")
    except Exception:
        pass
