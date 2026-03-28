"""
US Treasury yield service — no API key required.

Source: US Treasury CSV API for full yield curve (1M→30Y, daily, free, no key)
https://home.treasury.gov/resource-center/data-chart-center/interest-rates/
"""
import asyncio
import io
from datetime import datetime, timedelta

import httpx
import pandas as pd
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=64, ttl=settings.cache_ttl_fundamentals)

# CSV column names → our series keys
CSV_COL_MAP = {
    "1 Mo":   "US_1M",
    "2 Mo":   "US_2M",
    "3 Mo":   "US_3M",
    "6 Mo":   "US_6M",
    "1 Yr":   "US_1Y",
    "2 Yr":   "US_2Y",
    "3 Yr":   "US_3Y",
    "5 Yr":   "US_5Y",
    "7 Yr":   "US_7Y",
    "10 Yr":  "US_10Y",
    "20 Yr":  "US_20Y",
    "30 Yr":  "US_30Y",
}


def _treasury_csv_url(year: int, month: int) -> str:
    return (
        "https://home.treasury.gov/resource-center/data-chart-center/"
        f"interest-rates/daily-treasury-rates.csv/all/{year}{month:02d}"
        f"?type=daily_treasury_yield_curve&field_tdr_date_value={year}"
        f"&page&_format=csv"
    )


async def _fetch_treasury_month(year: int, month: int) -> pd.DataFrame:
    """Fetch one month of Treasury yield curve data from the CSV API."""
    url = _treasury_csv_url(year, month)
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return pd.DataFrame()
    except Exception:
        return pd.DataFrame()

    try:
        df = pd.read_csv(io.StringIO(resp.text))
        if df.empty or "Date" not in df.columns:
            return pd.DataFrame()

        # Rename columns to our keys
        rename = {}
        for csv_col, key in CSV_COL_MAP.items():
            if csv_col in df.columns:
                rename[csv_col] = key
        df = df.rename(columns=rename)

        # Parse date and set as index
        df["date"] = pd.to_datetime(df["Date"], format="%m/%d/%Y")
        df = df.drop(columns=["Date"])
        # Drop any columns we didn't map
        keep = [c for c in df.columns if c.startswith("US_") or c == "date"]
        df = df[keep]
        df = df.set_index("date").sort_index()
        # Convert to float
        for col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        return df
    except Exception:
        return pd.DataFrame()


async def _fetch_treasury_range(days: int = 380) -> pd.DataFrame:
    """Fetch Treasury yield data for the last N days across multiple months."""
    cache_key = f"treasury_range:{days}"
    if cache_key in _cache:
        return _cache[cache_key]

    today = datetime.today()
    months_needed = set()
    for d in range(0, days + 40, 28):
        dt = today - timedelta(days=d)
        months_needed.add((dt.year, dt.month))

    tasks = [_fetch_treasury_month(y, m) for y, m in sorted(months_needed, reverse=True)]
    results = await asyncio.gather(*tasks)
    frames = [r for r in results if not r.empty]

    if not frames:
        return pd.DataFrame()

    df = pd.concat(frames).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    cutoff = today - timedelta(days=days)
    df = df[df.index >= pd.Timestamp(cutoff)]
    _cache[cache_key] = df
    return df


async def get_yield_series(series_key: str, days: int = 380) -> pd.Series:
    """Returns Series with DatetimeIndex and float yields. Drops NaN."""
    df = await _fetch_treasury_range(days)
    if df.empty or series_key not in df.columns:
        return pd.Series(dtype=float)
    return df[series_key].dropna()


async def get_current_yield(series_key: str) -> float | None:
    try:
        s = await get_yield_series(series_key)
        if s.empty:
            return None
        return round(float(s.iloc[-1]), 3)
    except Exception:
        return None


async def get_yield_1y_ago(series_key: str) -> float | None:
    try:
        s = await get_yield_series(series_key, days=400)
        if len(s) < 2:
            return None
        target = datetime.today() - timedelta(days=365)
        idx = s.index.get_indexer([target], method="nearest")[0]
        return round(float(s.iloc[idx]), 3)
    except Exception:
        return None


async def get_history_list(series_key: str) -> list[dict]:
    try:
        s = await get_yield_series(series_key)
        return [
            {"date": str(dt.date()), "yield": round(float(val), 3)}
            for dt, val in zip(s.index, s)
        ]
    except Exception:
        return []
