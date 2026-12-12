import time
import logging
from collections import defaultdict, deque
from fastapi import HTTPException
from app.config import settings

logger = logging.getLogger(__name__)

# Redis setup
USE_REDIS = False
_redis = None

if settings.redis_url:
    try:
        import redis
        _redis = redis.from_url(settings.redis_url, decode_responses=True)
        _redis.ping()
        USE_REDIS = True
        logger.info("Rate limiter connected to Redis successfully")
    except Exception as e:
        logger.warning(f"Rate limiter failed to connect to Redis, falling back to in-memory: {e}")

# In-memory store fallback
_rate_windows: dict[str, deque] = defaultdict(deque)

def check_rate_limit(key: str):
    now = time.time()
    
    if USE_REDIS:
        try:
            # Sliding window using Redis sorted sets (zset)
            redis_key = f"ratelimit:{key}"
            clear_before = now - 60
            
            # Use redis transaction (pipeline) for atomic operations
            pipe = _redis.pipeline()
            pipe.zremrangebyscore(redis_key, 0, clear_before)
            pipe.zcard(redis_key)
            pipe.zadd(redis_key, {str(now): now})
            pipe.expire(redis_key, 60)
            res = pipe.execute()
            
            current_requests = res[1]
            if current_requests >= settings.rate_limit_per_minute:
                raise HTTPException(
                    status_code=429,
                    detail=f"Rate limit exceeded: {settings.rate_limit_per_minute} req/min",
                    headers={"Retry-After": "60"},
                )
            return
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Redis rate limiting error: {e}, falling back to in-memory")

    # In-memory fallback
    window = _rate_windows[key]
    while window and window[0] < now - 60:
        window.popleft()
    if len(window) >= settings.rate_limit_per_minute:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded: {settings.rate_limit_per_minute} req/min",
            headers={"Retry-After": "60"},
        )
    window.append(now)
