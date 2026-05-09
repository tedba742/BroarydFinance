"""Shared async HTTP client + retry helpers.

One factory for `httpx.AsyncClient` so every service gets the same timeouts,
header conventions, and transient-error retry behaviour. Migrate services
off raw `httpx.AsyncClient(...)` to these helpers as you touch them.

Two header sets cover almost every external source we hit:
- GENERIC_BROWSER_HEADERS — bare Mozilla UA, works for FRED, Treasury, ECB, OECD
- YAHOO_HEADERS           — full Chrome UA + Accept, required by Yahoo chart API
- SEC_HEADERS             — required UA convention for SEC EDGAR (be polite)
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import httpx

from config import settings


GENERIC_BROWSER_HEADERS: dict[str, str] = {
    "User-Agent": "Mozilla/5.0",
}

YAHOO_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}

SEC_HEADERS: dict[str, str] = {
    "User-Agent": "BroarydFinance Research research@broaryd.local",
    "Accept-Encoding": "gzip, deflate",
    "Host": "data.sec.gov",
}


@asynccontextmanager
async def get_client(
    *,
    timeout: float | None = None,
    headers: dict[str, str] | None = None,
    follow_redirects: bool = False,
) -> AsyncIterator[httpx.AsyncClient]:
    """Async context manager yielding a configured `httpx.AsyncClient`.

    Defaults: `http_timeout_default`, `GENERIC_BROWSER_HEADERS`, no redirect-follow.
    """
    async with httpx.AsyncClient(
        timeout=timeout if timeout is not None else settings.http_timeout_default,
        headers=headers or GENERIC_BROWSER_HEADERS,
        follow_redirects=follow_redirects,
    ) as client:
        yield client


_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def _retry_after_seconds(resp: httpx.Response, fallback: float) -> float:
    raw = resp.headers.get("Retry-After")
    if raw and raw.replace(".", "", 1).isdigit():
        return float(raw)
    return fallback


async def fetch_with_retry(
    client: httpx.AsyncClient,
    url: str,
    *,
    method: str = "GET",
    max_retries: int | None = None,
    base_backoff: float | None = None,
    **request_kwargs: Any,
) -> httpx.Response | None:
    """Issue a request with exponential-backoff retry on 429/5xx and transient network errors.

    Returns the final `httpx.Response` (which may still be a non-200 if all retries are exhausted),
    or `None` if every attempt raised a network/timeout exception.
    """
    retries = max_retries if max_retries is not None else settings.http_max_retries
    backoff_base = base_backoff if base_backoff is not None else settings.http_retry_base_backoff

    last_resp: httpx.Response | None = None
    for attempt in range(retries):
        try:
            resp = await client.request(method, url, **request_kwargs)
            last_resp = resp
            if resp.status_code not in _RETRYABLE_STATUS:
                return resp
            if attempt == retries - 1:
                return resp
            wait = _retry_after_seconds(resp, backoff_base * (2 ** attempt))
            await asyncio.sleep(wait)
        except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
            if attempt == retries - 1:
                return last_resp
            await asyncio.sleep(backoff_base * (2 ** attempt))
    return last_resp
