"""TTL cache decorators for async service functions.

Replaces the repetitive pattern:

    _cache: TTLCache = TTLCache(maxsize=32, ttl=...)

    async def fn(arg):
        if arg in _cache:
            return _cache[arg]
        result = await ...
        _cache[arg] = result
        return result

with:

    @cached(ttl=settings.cache_ttl_quotes, maxsize=32)
    async def fn(arg): ...

The cache key is built from positional + keyword args; values must be hashable.
For non-hashable args we fall back to `repr()` so the call still succeeds (and
is still cached, just less efficiently).
"""
from __future__ import annotations

import functools
from typing import Any, Awaitable, Callable, TypeVar

from cachetools import TTLCache

T = TypeVar("T")


def _make_key(args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
    try:
        return (args, tuple(sorted(kwargs.items())))
    except TypeError:
        return (repr(args), repr(sorted(kwargs.items())))


def cached(*, ttl: int, maxsize: int = 32) -> Callable[[Callable[..., Awaitable[T]]], Callable[..., Awaitable[T]]]:
    """Async TTL cache decorator. One cache per decorated function."""

    def decorator(fn: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        cache: TTLCache = TTLCache(maxsize=maxsize, ttl=ttl)

        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> T:
            key = _make_key(args, kwargs)
            if key in cache:
                return cache[key]
            result = await fn(*args, **kwargs)
            cache[key] = result
            return result

        wrapper.cache_clear = cache.clear  # type: ignore[attr-defined]
        wrapper.cache_info = lambda: {"size": len(cache), "maxsize": cache.maxsize, "ttl": cache.ttl}  # type: ignore[attr-defined]
        return wrapper

    return decorator
