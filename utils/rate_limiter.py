"""Simple rate limiter to avoid hammering job boards."""

import time
from functools import wraps
from typing import Callable

from utils.logger import get_logger

logger = get_logger(__name__)


def rate_limited(delay: float = 2.0):
    """Decorator: sleep `delay` seconds before executing the wrapped function."""

    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger.debug(f"Rate limit: waiting {delay}s before {func.__name__}")
            time.sleep(delay)
            return func(*args, **kwargs)

        return wrapper

    return decorator


class RateLimiter:
    """Context-manager based rate limiter."""

    def __init__(self, calls_per_second: float = 0.5):
        self.min_interval = 1.0 / calls_per_second
        self._last_call: float = 0.0

    def wait(self):
        elapsed = time.monotonic() - self._last_call
        sleep_time = self.min_interval - elapsed
        if sleep_time > 0:
            logger.debug(f"Rate limiter sleeping {sleep_time:.2f}s")
            time.sleep(sleep_time)
        self._last_call = time.monotonic()
