"""
FINRA Margin Debt — from FRED series BOGZ1FL663067003Q.
Quarterly data, measures speculative leverage in the market.
"""
import httpx
from cachetools import TTLCache

_cache: TTLCache = TTLCache(maxsize=4, ttl=86400)  # 24h — quarterly data

HEADERS = {"User-Agent": "Mozilla/5.0"}
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BOGZ1FL663067003Q"


def _parse_fred_csv(text: str) -> list[tuple[str, float]]:
    """Parse FRED CSV into list of (date, value) tuples."""
    rows = []
    for line in text.strip().split("\n")[1:]:  # skip header
        parts = line.split(",")
        if len(parts) == 2 and parts[1].strip() not in (".", ""):
            try:
                rows.append((parts[0].strip(), float(parts[1].strip())))
            except ValueError:
                continue
    return rows


async def get_margin_debt() -> dict:
    """Get latest margin debt level with YoY change and signal."""
    if "md" in _cache:
        return _cache["md"]

    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as c:
            r = await c.get(FRED_URL)
            if r.status_code != 200:
                return {"level_bn": None, "yoy_change_pct": None, "signal": "UNKNOWN", "description": "Could not fetch margin debt data."}
            rows = _parse_fred_csv(r.text)
    except Exception:
        return {"level_bn": None, "yoy_change_pct": None, "signal": "UNKNOWN", "description": "Could not fetch margin debt data."}

    if not rows:
        return {"level_bn": None, "yoy_change_pct": None, "signal": "UNKNOWN", "description": "No margin debt data available."}

    latest_date, latest_val = rows[-1]
    level_bn = round(latest_val / 1000, 1)  # Convert from millions to billions

    # YoY change: compare to value ~4 quarters ago
    yoy_change = None
    if len(rows) >= 5:
        prev_val = rows[-5][1]
        if prev_val > 0:
            yoy_change = round((latest_val - prev_val) / prev_val * 100, 1)

    # QoQ change (vs previous quarter)
    qoq_change = None
    if len(rows) >= 2:
        prev_q = rows[-2][1]
        if prev_q > 0:
            qoq_change = round((latest_val - prev_q) / prev_q * 100, 1)

    # Signal based on YoY growth rate (not absolute level)
    # Rapid margin debt growth historically precedes crashes (2000, 2007, 2021)
    if yoy_change is not None and yoy_change < -10:
        signal = "DELEVERAGING"
        desc = f"Margin debt down {abs(yoy_change):.1f}% YoY. Forced selling / risk reduction underway."
    elif yoy_change is not None and yoy_change > 40:
        signal = "EUPHORIA"
        desc = f"Margin debt surging +{yoy_change:.1f}% YoY. Extreme speculation — historically precedes major corrections."
    elif yoy_change is not None and yoy_change > 20:
        signal = "ELEVATED"
        desc = f"Margin debt up +{yoy_change:.1f}% YoY. Speculation rising, watch for reversals."
    elif yoy_change is not None:
        signal = "NORMAL"
        desc = f"Margin debt growth at {yoy_change:+.1f}% YoY — within normal range."
    else:
        signal = "UNKNOWN"
        desc = "Insufficient data to determine trend."

    result = {
        "level_bn": level_bn,
        "yoy_change_pct": yoy_change,
        "qoq_change_pct": qoq_change,
        "latest_date": latest_date,
        "signal": signal,
        "description": desc,
    }
    _cache["md"] = result
    return result
