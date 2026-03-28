"""
Central Bank Balance Sheets — Fed (WALCL) + ECB (ECBASSETSW) from FRED.
Full history back to 2002 (Fed) and 1999 (ECB).
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}


async def _fetch_fred_series(series_id: str, client: httpx.AsyncClient) -> list[tuple[str, float]]:
    """Fetch a FRED series and return (date, value) pairs."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        r = await client.get(url, timeout=15.0)
        if r.status_code != 200:
            return []
        rows = []
        for line in r.text.strip().split("\n")[1:]:
            parts = line.split(",")
            if len(parts) == 2 and parts[1].strip() not in (".", ""):
                try:
                    rows.append((parts[0].strip(), float(parts[1].strip())))
                except ValueError:
                    continue
        return rows
    except Exception:
        return []


def _find_val_at(rows: list[tuple[str, float]], target_year: int) -> float | None:
    """Find value closest to Jan 1 of target_year."""
    target = f"{target_year}-01"
    for date, val in rows:
        if date.startswith(target):
            return val
    return None


def _pct_change(current: float | None, ref: float | None) -> float | None:
    if current is None or ref is None or ref == 0:
        return None
    return round((current - ref) / ref * 100, 1)


def _process(rows: list[tuple[str, float]], divisor: float) -> dict:
    if not rows:
        return {
            "current_t": None, "peak_t": None, "peak_date": None,
            "from_peak_pct": None,
            "change_1y_pct": None, "change_3y_pct": None,
            "history": [], "milestones": [],
        }

    current_raw = rows[-1][1]
    current = round(current_raw / divisor, 2)

    # Peak
    peak_date, peak_raw = max(rows, key=lambda x: x[1])
    peak = round(peak_raw / divisor, 2)
    from_peak = round((current_raw - peak_raw) / peak_raw * 100, 1)

    # Full history for chart (downsample to monthly for chart perf: ~1 per 4 weeks)
    step = max(1, len(rows) // 300)
    history = [{"date": d, "value": round(v / divisor, 2)} for d, v in rows[::step]]
    # Always include last point
    if rows[-1][0] != history[-1]["date"]:
        history.append({"date": rows[-1][0], "value": current})

    # YoY and 3Y changes
    one_year_ago = rows[-52][1] if len(rows) > 52 else None
    three_years_ago = rows[-156][1] if len(rows) > 156 else None

    # Key milestones
    milestones = []
    milestone_years = [2007, 2009, 2015, 2020, 2022]
    for y in milestone_years:
        val = _find_val_at(rows, y)
        if val is not None:
            milestones.append({"year": y, "value_t": round(val / divisor, 2)})

    return {
        "current_t": current,
        "peak_t": peak,
        "peak_date": peak_date,
        "from_peak_pct": from_peak,
        "change_1y_pct": _pct_change(current_raw, one_year_ago),
        "change_3y_pct": _pct_change(current_raw, three_years_ago),
        "history": history,
        "milestones": milestones,
    }


async def get_central_banks() -> dict:
    """Get Fed and ECB balance sheet sizes with full history."""
    if "cb" in _cache:
        return _cache["cb"]

    async with httpx.AsyncClient(headers=HEADERS) as c:
        fed_rows, ecb_rows = await asyncio.gather(
            _fetch_fred_series("WALCL", c),
            _fetch_fred_series("ECBASSETSW", c),
        )

    # Fed: reported in millions of USD
    fed = _process(fed_rows, 1_000_000)
    # ECB: reported in millions of EUR
    ecb = _process(ecb_rows, 1_000_000)

    result = {
        "fed": {**fed, "label": "Federal Reserve", "currency": "USD"},
        "ecb": {**ecb, "label": "European Central Bank", "currency": "EUR"},
    }
    _cache["cb"] = result
    return result
