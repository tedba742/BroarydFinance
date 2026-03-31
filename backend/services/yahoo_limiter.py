"""
Global Yahoo Finance rate limiter — shared across all services.

Yahoo's undocumented rate limit is roughly 60-100 requests per minute
per IP. When exceeded, it returns 429 Too Many Requests. This module
provides a request queue that serializes Yahoo calls with enforced
delays, plus exponential backoff on 429.
"""
import asyncio
import logging
import time

import httpx

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# All Yahoo requests are serialized through this lock
_lock = asyncio.Lock()
_last_request_time: float = 0.0
_min_delay: float = 1.5           # seconds between requests (increases on 429)
_cooldown_until: float = 0.0       # monotonic time — if set, we're in cooldown


async def yahoo_get(
    url: str,
    params: dict | None = None,
    *,
    max_retries: int = 4,
    timeout: float = 15.0,
) -> httpx.Response | None:
    """Rate-limited GET to Yahoo Finance with retry on 429.

    All Yahoo requests across all services are serialized.
    Returns the httpx.Response on success, or None on failure.
    """
    global _last_request_time, _min_delay, _cooldown_until

    for attempt in range(max_retries + 1):
        async with _lock:
            # Respect cooldown from a previous 429
            now = time.monotonic()
            if _cooldown_until > now:
                wait = _cooldown_until - now
                logger.info("Yahoo cooldown: waiting %.1fs...", wait)
                await asyncio.sleep(wait)

            # Enforce minimum delay between requests
            now = time.monotonic()
            elapsed = now - _last_request_time
            if elapsed < _min_delay:
                await asyncio.sleep(_min_delay - elapsed)

            _last_request_time = time.monotonic()

            try:
                async with httpx.AsyncClient(headers=HEADERS, timeout=timeout) as c:
                    r = await c.get(url, params=params)
            except Exception as e:
                logger.warning("Yahoo request failed for %s: %s", url, e)
                return None

        # Success
        if r.status_code != 429:
            # Reset delay to normal on success
            if _min_delay > 1.0:
                _min_delay = 1.0
            return r

        # Rate limited — set a cooldown for ALL requests
        backoff = 10 * (2 ** attempt)  # 10s, 20s, 40s, 80s
        _cooldown_until = time.monotonic() + backoff
        _min_delay = min(_min_delay * 1.5, 4.0)  # Slow down future requests
        logger.warning(
            "Yahoo 429 for %s — cooldown %ds (attempt %d/%d)",
            url.split("/")[-1].split("?")[0],
            backoff, attempt + 1, max_retries + 1,
        )
        await asyncio.sleep(backoff)

    logger.warning("Yahoo rate limit exhausted for %s after %d attempts", url, max_retries + 1)
    return None
