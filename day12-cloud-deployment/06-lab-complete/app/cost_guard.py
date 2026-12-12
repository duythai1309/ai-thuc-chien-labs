import time
import logging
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
        logger.info("Cost Guard connected to Redis successfully")
    except Exception as e:
        logger.warning(f"Cost Guard failed to connect to Redis, falling back to in-memory: {e}")

# In-memory fallback
_daily_cost = 0.0
_cost_reset_day = time.strftime("%Y-%m-%d")

def check_and_record_cost(input_tokens: int, output_tokens: int):
    global _daily_cost, _cost_reset_day
    today = time.strftime("%Y-%m-%d")
    cost = (input_tokens / 1000) * 0.00015 + (output_tokens / 1000) * 0.0006

    if USE_REDIS:
        try:
            redis_key = f"cost:{today}"
            current_cost = float(_redis.get(redis_key) or 0.0)
            if current_cost >= settings.daily_budget_usd:
                raise HTTPException(503, "Daily budget exhausted. Try tomorrow.")
            
            if cost > 0:
                _redis.incrbyfloat(redis_key, cost)
                _redis.expire(redis_key, 24 * 3600)  # TTL of 1 day
            return current_cost + cost
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Redis cost guard error: {e}, falling back to in-memory")

    # In-memory fallback
    if today != _cost_reset_day:
        _daily_cost = 0.0
        _cost_reset_day = today
    if _daily_cost >= settings.daily_budget_usd:
        raise HTTPException(503, "Daily budget exhausted. Try tomorrow.")
    _daily_cost += cost
    return _daily_cost

def get_current_cost() -> float:
    today = time.strftime("%Y-%m-%d")
    if USE_REDIS:
        try:
            return float(_redis.get(f"cost:{today}") or 0.0)
        except Exception:
            pass
    return _daily_cost
